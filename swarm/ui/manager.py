"""SwarmLabManager: live orchestration and real telemetry for Swarm Lab."""

from __future__ import annotations

import asyncio
import hashlib
import json
from pathlib import Path
import random
import shutil
import socket
import threading
import time
from typing import Any

from werkzeug.serving import make_server

from swarm.common.config import REPO_ROOT, AppConfig
from swarm.common.manifest import Manifest, load_manifest
from swarm.peer.conn import PeerConnection
from swarm.peer.node import PeerNode
from swarm.peer.throttle import TokenBucket, is_cross_transit
from swarm.tracker.app import create_tracker_app


def find_free_port(start_port: int = 17000) -> int:
    port = start_port
    while port < 65535:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                port += 1
    raise RuntimeError("No free port available")


class LabPeerNode(PeerNode):
    """PeerNode subclass tailored for live visualization, event logging and fault injection."""

    def __init__(self, manager: SwarmLabManager, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.manager = manager
        self.want_download: bool = (self.role != "seed")
        self.last_announce_peers: list[str] = []
        self.chunk_sources: dict[int, str] = {}

    async def _announce(self, event: str = "") -> dict:
        data = await super()._announce(event)
        peers = data.get("peers", [])
        peer_ids = [p["peer_id"] for p in peers if p.get("peer_id") != self.peer_id]
        self.last_announce_peers = peer_ids

        # If downloading or starting, record tracker assignment
        if event in ("started", "") and (self.want_download or self.role != "seed"):
            self.manager.record_assignment(self.peer_id, self.manifest.name, peer_ids)
        return data

    def delete_chunk(self, index: int) -> bool:
        self.chunk_sources.pop(index, None)
        ok = self.storage.delete_chunk(index)
        if ok:
            if self.role == "seed":
                self.role = "leecher"
            if self.manager.auto_heal:
                self._schedule_refill()
            return True
        return False

    def on_piece(self, conn: PeerConnection, index: int, data: bytes) -> None:
        if index in self.storage.have:
            self._fill_pipeline(conn)
            return

        ok = self.storage.verify_and_write(index, data)
        if ok:
            src = conn.remote_id or "unknown"
            self.chunk_sources[index] = src
            self.manager.update_chunk_source(self.peer_id, self.manifest.name, index, src)

            for c in list(self.conns.values()):
                c.send_have(index)
            have_cnt = len(self.storage.have)
            tot_cnt = self.manifest.num_chunks
            pct = (have_cnt / tot_cnt) * 100.0

            if self.storage.is_complete and self.role != "seed":
                self.completed_at = time.time()
                self.role = "seed"
                self.want_download = False
                self.manager.add_log(f"{self.peer_id} finished {self.manifest.name} and is now a seed for it", "done")
                asyncio.create_task(self._announce("completed"))
            else:
                self.manager.add_log(f"{self.peer_id} ← {conn.remote_id}: chunk {index} verified, HAVE {index} sent to neighbours", "ok")
                self._schedule_refill()
        else:
            self.hash_fail += 1
            self.rerequests += 1
            self.bad_sources.setdefault(index, set()).add(conn.remote_id)
            self.manager.add_log(f"{self.peer_id}: chunk {index} from {conn.remote_id} failed its SHA-256 check. Discarded, {conn.remote_id} skipped for this chunk", "bad")
            if self.manager.auto_heal:
                self._schedule_refill()

    def on_connection_closed(self, conn: PeerConnection) -> None:
        in_flight_count = len(conn.in_flight)
        super().on_connection_closed(conn)
        if in_flight_count > 0:
            self.manager.add_log(
                f"Connection closed to {conn.remote_id or 'neighbour'}; {in_flight_count} in-flight request(s) went back to the queue",
                "bad",
            )


class LabPeerFileState:
    """State for one file hosted on a managed peer."""

    def __init__(self, manifest: Manifest, file_path: Path, port: int, role: str) -> None:
        self.manifest = manifest
        self.file_path = file_path
        self.port = port
        self.role = role
        self.node: LabPeerNode | None = None
        self.task: asyncio.Task | None = None
        self.have: set[int] = set()
        self.want: bool = (role != "seed")
        self.fly: list[dict] = []
        self.nb: list[str] = []
        self.up_chunks: int = 0
        self.chunk_sources: dict[int, str] = {}


class ManagedPeer:
    """A peer entity in Swarm Lab which can share or download multiple files."""

    def __init__(self, peer_id: str, group: str = "B") -> None:
        self.id = peer_id
        self.group = group
        self.alive = True
        self.noisy = False
        self.sel: str = ""
        self.files: dict[str, LabPeerFileState] = {}  # filename -> LabPeerFileState


class SwarmLabManager:
    """Central coordinator for Tracker, ManagedPeers, event loop, and telemetry."""

    def __init__(self, cfg: AppConfig, tracker_port: int = 5000) -> None:
        self.cfg = cfg
        self.requested_tracker_port = tracker_port
        self.actual_tracker_port = tracker_port
        self.tracker_url = ""
        self.tracker_server = None
        self.tracker_thread: threading.Thread | None = None

        self.lab_dir = REPO_ROOT / "runs" / "ui"
        self.peers_dir = self.lab_dir / "peers"
        self.control_path = self.lab_dir / "control.json"

        # Discover manifests from data/
        self.manifests: dict[str, Manifest] = {}
        self._discover_manifests()

        # State storage
        self.peers: dict[str, ManagedPeer] = {}
        self.tick = 0
        self.paused = False
        self.auto_heal = True
        self.delay_level = 3  # 1 to 8
        self.corrupt_prob_pct = 40.0  # 0 to 100
        self.log: list[dict] = []
        self.assign: list[dict] = []
        self.peer_counter = 0

        self._lock = threading.RLock()
        self._next_port = 17001

        # Background asyncio loop
        self.loop = asyncio.new_event_loop()
        self.loop_thread = threading.Thread(target=self._run_async_loop, daemon=True, name="swarm-ui-loop")
        self.loop_thread.start()

        # Start tracker and initialize lab
        self._start_tracker()
        self._write_control_file()
        self.reset()

        # Start periodic tick thread
        self.tick_thread = threading.Thread(target=self._tick_loop, daemon=True, name="swarm-ui-tick")
        self.tick_thread.start()

    def _discover_manifests(self) -> None:
        data_dir = REPO_ROOT / "data"
        if not data_dir.exists():
            return
        for p in sorted(data_dir.glob("*.manifest.json")):
            try:
                m = load_manifest(p)
                self.manifests[m.name] = m
            except Exception as e:
                print(f"[ui] Error loading manifest {p}: {e}")

    def _allocate_port(self) -> int:
        with self._lock:
            p = find_free_port(self._next_port)
            self._next_port = p + 1
            return p

    def _run_async_loop(self) -> None:
        asyncio.set_event_loop(self.loop)
        self.loop.run_forever()

    def _start_tracker(self) -> None:
        tracker_app, _table, _stop_event = create_tracker_app(self.cfg)
        port = find_free_port(self.requested_tracker_port)
        self.tracker_server = make_server("127.0.0.1", port, tracker_app, threaded=True)
        self.actual_tracker_port = port
        self.tracker_url = f"http://127.0.0.1:{self.actual_tracker_port}"
        print(f"[ui] Tracker running at {self.tracker_url}")
        self.tracker_thread = threading.Thread(target=self.tracker_server.serve_forever, daemon=True, name="swarm-ui-tracker")
        self.tracker_thread.start()

    def _write_control_file(self) -> None:
        self.lab_dir.mkdir(parents=True, exist_ok=True)
        rtt = self.delay_level * 25.0
        data = {
            "rtt_ms": rtt,
            "loss_pct": 0.0,
            "corrupt_prob": self.corrupt_prob_pct / 100.0,
        }
        try:
            self.control_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        except Exception:
            pass

    def add_log(self, message: str, kind: str = "info") -> None:
        with self._lock:
            self.log.insert(0, {"t": self.tick, "m": message, "k": kind})
            if len(self.log) > 100:
                self.log.pop()

    def record_assignment(self, peer_id: str, filename: str, peer_list: list[str]) -> None:
        with self._lock:
            self.assign.insert(0, {
                "t": self.tick,
                "p": peer_id,
                "f": filename,
                "l": peer_list,
            })
            if len(self.assign) > 15:
                self.assign.pop()

            msg = (
                f"Tracker → {peer_id}: for {filename}, talk to {', '.join(peer_list)}"
                if peer_list
                else f"Tracker → {peer_id}: nobody is sharing {filename} right now"
            )
            self.add_log(msg, "info" if peer_list else "bad")

    def reset(self) -> None:
        with self._lock:
            # Stop all peers
            for peer in list(self.peers.values()):
                self._stop_all_peer_files(peer)
            self.peers.clear()

            # Clean peers dir
            if self.peers_dir.exists():
                try:
                    shutil.rmtree(self.peers_dir)
                except Exception:
                    pass
            self.peers_dir.mkdir(parents=True, exist_ok=True)

            self.log.clear()
            self.assign.clear()
            self.tick = 0
            self.paused = False

            # Initialize seed-1, peer-1, peer-2, peer-3
            seed_p = self.add_peer("seed-1", group="A")
            p1 = self.add_peer("peer-1", group="B")
            p2 = self.add_peer("peer-2", group="B")
            p3 = self.add_peer("peer-3", group="C")
            self.peer_counter = 3

            # Seed first available manifest (e.g. file_10mb.bin) on seed-1
            fnames = list(self.manifests.keys())
            if fnames:
                first_file = fnames[0]
                self.seed_file("seed-1", first_file)
                # If a second file is available, also seed it
                if len(fnames) > 1:
                    self.seed_file("seed-1", fnames[1])

            self.add_log("Tracker is up. seed-1 is sharing files. Try Download on peer-1.", "info")

    def add_peer(self, peer_id: str | None = None, group: str = "B") -> ManagedPeer:
        with self._lock:
            if not peer_id:
                self.peer_counter += 1
                peer_id = f"peer-{self.peer_counter}"
            peer = ManagedPeer(peer_id, group=group)
            if self.manifests:
                peer.sel = next(iter(self.manifests.keys()))
            self.peers[peer_id] = peer
            (self.peers_dir / peer_id).mkdir(parents=True, exist_ok=True)
            self.add_log(f"A new empty peer joined: {peer_id}", "info")
            return peer

    def delete_peer(self, peer_id: str) -> None:
        with self._lock:
            peer = self.peers.pop(peer_id, None)
            if not peer:
                return
            self._stop_all_peer_files(peer)
            peer_dir = self.peers_dir / peer_id
            if peer_dir.exists():
                try:
                    shutil.rmtree(peer_dir)
                except Exception:
                    pass
            self.add_log(f"{peer_id} left the swarm", "bad")

    def kill_peer(self, peer_id: str) -> None:
        with self._lock:
            peer = self.peers.get(peer_id)
            if not peer or not peer.alive:
                return
            peer.alive = False

            lost_requests = 0
            for st in peer.files.values():
                if st.node:
                    for conn in list(st.node.conns.values()):
                        lost_requests += len(conn.in_flight)
                    st.have = set(st.node.storage.have)

            self._stop_all_peer_files(peer, keep_storage=True)
            self.add_log(
                f"{peer_id} was killed. Neighbours saw the connection close; {lost_requests} in-flight request(s) went back to the queue",
                "bad",
            )

    def revive_peer(self, peer_id: str) -> None:
        with self._lock:
            peer = self.peers.get(peer_id)
            if not peer or peer.alive:
                return
            peer.alive = True
            for fname, st in list(peer.files.items()):
                # Restart node
                self._start_node_for_file(peer, fname, is_seed=(st.role == "seed"), want_download=st.want)
            self.add_log(f"{peer_id} is back online", "ok")

    def seed_file(self, peer_id: str, filename: str) -> None:
        with self._lock:
            peer = self.peers.get(peer_id)
            if not peer or filename not in self.manifests:
                return
            manifest = self.manifests[filename]
            src_file = REPO_ROOT / "data" / filename
            if not src_file.exists():
                self.add_log(f"Error: {filename} does not exist in data/", "bad")
                return

            dest_file = self.peers_dir / peer_id / filename
            if not dest_file.exists() or dest_file.stat().st_size != manifest.size:
                try:
                    shutil.copyfile(src_file, dest_file)
                except Exception as exc:
                    self.add_log(f"Error copying {filename}: {exc}", "bad")
                    return

            st = peer.files.get(filename)
            if st and st.node:
                self._stop_file_node(st)

            port = st.port if st else self._allocate_port()
            file_st = LabPeerFileState(manifest, dest_file, port, role="seed")
            file_st.want = False
            file_st.have = set(range(manifest.num_chunks))
            file_st.chunk_sources = {i: "seed origin" for i in range(manifest.num_chunks)}
            peer.files[filename] = file_st

            if peer.alive:
                self._start_node_for_file(peer, filename, is_seed=True, want_download=False)
            self.add_log(f"{peer_id} now holds all of {filename} and tells the tracker", "info")

    def download_file(self, peer_id: str, filename: str) -> None:
        with self._lock:
            peer = self.peers.get(peer_id)
            if not peer or filename not in self.manifests:
                return
            manifest = self.manifests[filename]
            dest_file = self.peers_dir / peer_id / filename

            st = peer.files.get(filename)
            if st and len(st.have) >= manifest.num_chunks:
                self.add_log(f"{peer_id} already has all of {filename}", "info")
                return

            if not st:
                port = self._allocate_port()
                st = LabPeerFileState(manifest, dest_file, port, role="leecher")
                peer.files[filename] = st

            st.want = True
            if peer.alive:
                if not st.node:
                    self._start_node_for_file(peer, filename, is_seed=False, want_download=True)
                else:
                    st.node.want_download = True
                    asyncio.run_coroutine_threadsafe(st.node._announce(""), self.loop)
                    asyncio.run_coroutine_threadsafe(self._reconnect_neighbours(st.node), self.loop)

    def remove_file(self, peer_id: str, filename: str) -> None:
        with self._lock:
            peer = self.peers.get(peer_id)
            if not peer or filename not in peer.files:
                return
            st = peer.files.pop(filename)
            self._stop_file_node(st)
            if st.file_path.exists():
                try:
                    st.file_path.unlink()
                except Exception:
                    pass
            self.add_log(f"{filename} removed from {peer_id}", "bad")

    def update_chunk_source(self, peer_id: str, filename: str, index: int, source: str) -> None:
        with self._lock:
            p = self.peers.get(peer_id)
            if p and filename in p.files:
                p.files[filename].chunk_sources[index] = source

    def set_auto_heal(self, enabled: bool) -> None:
        with self._lock:
            self.auto_heal = enabled
            msg = f"Auto-healing {'enabled' if enabled else 'disabled (chunks stay missing when deleted)'}"
            self.add_log(msg, "info")
            if enabled:
                for p in self.peers.values():
                    if not p.alive:
                        continue
                    for st in p.files.values():
                        if st.node and not st.node.storage.is_complete:
                            st.node._schedule_refill()

    def create_file(self, size_mb: int, name: str | None = None) -> Manifest:
        with self._lock:
            size_mb = max(1, min(200, size_mb))
            data_dir = REPO_ROOT / "data"
            data_dir.mkdir(parents=True, exist_ok=True)
            if not name or not name.strip():
                name = f"file_{size_mb}mb.bin"
            name = name.strip()
            if not name.endswith(".bin"):
                name = f"{name}.bin"

            bin_path = data_dir / name
            manifest_path = data_dir / name.replace(".bin", ".manifest.json")

            chunk_size = self.cfg.file.chunk_size
            total_bytes = size_mb * 1024 * 1024
            rng = random.Random(int(time.time() * 1000) % 100000)
            chunk_hashes: list[str] = []
            remaining = total_bytes

            with bin_path.open("wb") as f:
                while remaining > 0:
                    to_write = min(chunk_size, remaining)
                    block = rng.randbytes(to_write)
                    f.write(block)
                    chunk_hashes.append(hashlib.sha256(block).hexdigest())
                    remaining -= to_write

            from swarm.common.manifest import manifest_hash
            raw = {
                "name": name,
                "size": total_bytes,
                "chunk_size": chunk_size,
                "num_chunks": len(chunk_hashes),
                "chunk_hashes": chunk_hashes,
            }
            manifest_path.write_text(json.dumps(raw, indent=2) + "\n", encoding="utf-8")
            fid = manifest_hash(raw)
            manifest = Manifest(
                name=raw["name"],
                size=raw["size"],
                chunk_size=raw["chunk_size"],
                num_chunks=raw["num_chunks"],
                chunk_hashes=raw["chunk_hashes"],
                file_id=fid,
            )
            self.manifests[manifest.name] = manifest

            if "seed-1" in self.peers:
                self.seed_file("seed-1", manifest.name)

            self.add_log(f"New file created & shared: {manifest.name} ({manifest.num_chunks} chunks, {size_mb} MB)", "info")
            return manifest

    def delete_chunk(self, peer_id: str, filename: str, chunk_index: int) -> bool:
        with self._lock:
            peer = self.peers.get(peer_id)
            if not peer or filename not in peer.files:
                return False
            st = peer.files[filename]
            st.chunk_sources.pop(chunk_index, None)
            if st.node:
                ok = st.node.delete_chunk(chunk_index)
                if ok:
                    st.have = set(st.node.storage.have)
                    self.add_log(f"Chunk {chunk_index} of {filename} deleted from {peer_id}", "bad")
                    return True
            elif chunk_index in st.have:
                st.have.remove(chunk_index)
                self.add_log(f"Chunk {chunk_index} of {filename} deleted from {peer_id}", "bad")
                return True
            return False

    def toggle_noisy(self, peer_id: str) -> None:
        with self._lock:
            peer = self.peers.get(peer_id)
            if not peer:
                return
            peer.noisy = not peer.noisy
            prob = (self.corrupt_prob_pct / 100.0) if peer.noisy else 0.0
            for st in peer.files.values():
                if st.node:
                    st.node.corrupt_prob = prob
            msg = f"{peer_id} will now corrupt some chunks it sends" if peer.noisy else f"{peer_id} sends clean data again"
            self.add_log(msg, "info")

    def set_corrupt_prob(self, pct: float) -> None:
        with self._lock:
            self.corrupt_prob_pct = max(0.0, min(100.0, pct))
            prob = self.corrupt_prob_pct / 100.0
            for peer in self.peers.values():
                if peer.noisy:
                    for st in peer.files.values():
                        if st.node:
                            st.node.corrupt_prob = prob
            self._write_control_file()

    def set_delay_level(self, level: int) -> None:
        with self._lock:
            self.delay_level = max(1, min(8, level))
            self._write_control_file()
            # Update token bucket rate & writer delays
            rtt = self.delay_level * 25.0
            rate = max(0.5, 6.0 / self.delay_level)
            for peer in self.peers.values():
                for st in peer.files.values():
                    if st.node:
                        if st.node.upload_bucket:
                            st.node.upload_bucket.set_rate_mbps(rate)
                        for conn in st.node.conns.values():
                            if hasattr(conn.writer, "update_condition"):
                                conn.writer.update_condition(rtt, 0.0)

    def set_paused(self, paused: bool) -> None:
        with self._lock:
            self.paused = paused

    def _start_node_for_file(self, peer: ManagedPeer, filename: str, is_seed: bool, want_download: bool) -> None:
        st = peer.files[filename]
        rtt = self.delay_level * 25.0
        rate = max(0.5, 6.0 / self.delay_level)
        prob = (self.corrupt_prob_pct / 100.0) if peer.noisy else 0.0

        emulate_params = {
            "rtt_ms": rtt,
            "loss_pct": 0.0,
            "rate_mbps": rate,
        }

        role = "seed" if is_seed else "leecher"
        node = LabPeerNode(
            manager=self,
            cfg=self.cfg,
            role=role,
            manifest=st.manifest,
            tracker_url=self.tracker_url,
            bind_host="127.0.0.1",
            port=st.port,
            peer_id=peer.id,
            group=peer.group,
            file_path=st.file_path,
            advertised_ip="127.0.0.1",
            emulate_params=emulate_params,
            corrupt_prob=prob,
            control_path=self.control_path,
        )
        node.want_download = want_download
        node.chunk_sources = dict(st.chunk_sources)

        # Throttle upload so chunk visual animations are clearly observable
        node.upload_bucket = TokenBucket(rate)

        st.node = node

        async def _run():
            try:
                await node.run()
            except asyncio.CancelledError:
                pass
            except Exception as e:
                print(f"[ui] Exception in node {peer.id} ({filename}): {e}")

        st.task = asyncio.run_coroutine_threadsafe(_run(), self.loop)

    async def _reconnect_neighbours(self, node: LabPeerNode) -> None:
        for info in list(node.known_peers.values()):
            if info["peer_id"] not in node.conns and info["peer_id"] != node.peer_id:
                asyncio.create_task(node._connect_outbound(info))

    def _stop_file_node(self, st: LabPeerFileState) -> None:
        if st.node:
            node = st.node
            st.have = set(node.storage.have)
            st.node = None

            async def _stop():
                node._stop_event.set()
                if st.task and not st.task.done():
                    st.task.cancel()
                for c in list(node.conns.values()):
                    await c.close()
                if node._server:
                    node._server.close()
                    await node._server.wait_closed()
                await node._announce("stopped")
                node.storage.close()

            asyncio.run_coroutine_threadsafe(_stop(), self.loop)
        st.task = None

    def _stop_all_peer_files(self, peer: ManagedPeer, keep_storage: bool = False) -> None:
        for st in peer.files.values():
            self._stop_file_node(st)

    def _tick_loop(self) -> None:
        while True:
            time.sleep(0.5)
            if self.paused:
                continue
            with self._lock:
                self.tick += 1
                # Sync live metrics
                for peer in self.peers.values():
                    for st in peer.files.values():
                        if st.node:
                            st.have = set(st.node.storage.have)
                            st.fly = [
                                {"c": c_idx, "from": conn.remote_id}
                                for conn in st.node.conns.values()
                                for c_idx in conn.in_flight
                            ]
                            st.nb = [conn.remote_id for conn in st.node.conns.values() if conn.remote_id]
                            st.up_chunks = int(st.node.total_up_bytes / max(st.manifest.chunk_size, 1))
                            st.want = st.node.want_download and not st.node.storage.is_complete

    def get_snapshot(self) -> dict[str, Any]:
        with self._lock:
            files_info = {m.name: m.num_chunks for m in self.manifests.values()}

            peers_list = []
            for p in self.peers.values():
                files_data = {}
                total_up = 0
                for fname, st in p.files.items():
                    have_list = sorted(list(st.node.storage.have if st.node else st.have))
                    fly_list = list(st.fly)
                    nb_list = list(st.nb)
                    want_bool = st.want
                    up_c = st.up_chunks
                    total_up += up_c
                    files_data[fname] = {
                        "have": have_list,
                        "fly": fly_list,
                        "nb": nb_list,
                        "want": want_bool,
                        "idle": 0,
                        "sources": {str(k): v for k, v in (st.node.chunk_sources if st.node else st.chunk_sources).items()},
                    }

                peers_list.append({
                    "id": p.id,
                    "alive": p.alive,
                    "noisy": p.noisy,
                    "sel": p.sel or (next(iter(self.manifests.keys())) if self.manifests else ""),
                    "files": files_data,
                    "up": total_up,
                })

            return {
                "files": files_info,
                "peers": peers_list,
                "assign": list(self.assign),
                "log": list(self.log),
                "t": self.tick,
                "paused": self.paused,
                "auto_heal": self.auto_heal,
                "delay": self.delay_level,
                "corrupt": self.corrupt_prob_pct,
            }

    def close(self) -> None:
        with self._lock:
            for peer in self.peers.values():
                self._stop_all_peer_files(peer)
            if self.tracker_server:
                self.tracker_server.shutdown()
            self.loop.call_soon_threadsafe(self.loop.stop)
