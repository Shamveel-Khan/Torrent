"""PeerNode: asyncio P2P peer acting as uploader and downloader."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
import random
import time
import urllib.parse
import urllib.request

from swarm.common.config import AppConfig
from swarm.common.manifest import Manifest, load_manifest
from swarm.common.telemetry import TelemetryWriter
from swarm.peer.conn import PeerConnection
from swarm.peer.picker import PiecePicker
from swarm.peer.storage import PieceStorage
from swarm.peer.throttle import TokenBucket, ShapedWriter, is_cross_transit


class PeerNode:
    """Single asyncio process representing a seed or leecher."""

    def __init__(
        self,
        cfg: AppConfig,
        role: str,
        manifest: Manifest,
        tracker_url: str,
        bind_host: str,
        port: int,
        peer_id: str,
        group: str,
        file_path: Path,
        advertised_ip: str | None = None,
        start_at: float = 0.0,
        emulate_params: dict | None = None,
        corrupt_prob: float = 0.0,
        telemetry_path: Path | None = None,
        control_path: Path | None = None,
    ) -> None:
        self.cfg = cfg
        self.role = role
        self.manifest = manifest
        self.tracker_url = tracker_url.rstrip("/")
        self.bind_host = bind_host
        self.port = port
        self.peer_id = peer_id
        self.group = group
        self.advertised_ip = advertised_ip
        self.start_at = start_at
        self.emulate_params = emulate_params or {}
        self.corrupt_prob = corrupt_prob
        self.control_path = control_path

        self.storage = PieceStorage(manifest, file_path, is_seed=(role == "seed"))
        self.telemetry = TelemetryWriter(telemetry_path, peer_id)
        self.picker = PiecePicker(random_first_count=cfg.peer.random_first_count)
        if self.emulate_params and "rate_mbps" in self.emulate_params:
            self.upload_bucket: TokenBucket | None = TokenBucket(float(self.emulate_params["rate_mbps"]))
        else:
            self.upload_bucket = None

        self.conns: dict[str, PeerConnection] = {}  # remote_peer_id -> PeerConnection
        self.known_peers: dict[str, dict] = {}
        self.connecting: set[str] = set()
        self.bad_sources: dict[int, set[str]] = {}

        self.total_up_bytes = 0
        self.total_down_bytes = 0
        self._last_up_bytes = 0
        self._last_down_bytes = 0
        self._last_rate_t = time.monotonic()
        self.up_rate_bps: float = 0.0
        self.down_rate_bps: float = 0.0
        self.pending_pick_info: dict[int, dict[str, object]] = {}

        self.hash_fail = 0
        self.rerequests = 0
        self.completed_at: float | None = None
        self._stop_event = asyncio.Event()
        self._server: asyncio.AbstractServer | None = None

    def _in_flight_all(self) -> set[int]:
        s: set[int] = set()
        for c in self.conns.values():
            s.update(c.in_flight.keys())
        return s

    async def _announce(self, event: str = "") -> dict:
        params = {
            "file_id": self.manifest.file_id,
            "peer_id": self.peer_id,
            "port": self.port,
            "event": event,
            "group": self.group,
            "uploaded": self.total_up_bytes,
            "downloaded": self.total_down_bytes,
            "left": self.storage.bytes_left,
            "bitfield": self.storage.bitfield_hex(),
        }
        if self.advertised_ip:
            params["ip"] = self.advertised_ip
        url = f"{self.tracker_url}/announce?{urllib.parse.urlencode(params)}"

        def _do_req() -> dict:
            with urllib.request.urlopen(url, timeout=5) as resp:
                return json.loads(resp.read().decode("utf-8"))

        try:
            data = await asyncio.to_thread(_do_req)
            for p in data.get("peers", []):
                pid = p["peer_id"]
                if pid != self.peer_id:
                    self.known_peers[pid] = p
            self.telemetry.emit("event", name="announce", event=event or "heartbeat", peers_count=len(data.get("peers", [])))
            return data
        except Exception as exc:
            self.telemetry.emit("event", name="announce_error", error=str(exc))
            return {}

    async def _handle_inbound(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        conn = PeerConnection(self, reader, writer, outbound=False)
        try:
            await conn.perform_handshake()
        except Exception:
            await conn.close()
            return
        if not self._register_connection(conn):
            await conn.close()
            return
        conn.start_writer()
        await conn.read_loop()

    async def _connect_outbound(self, peer_info: dict) -> None:
        pid = peer_info["peer_id"]
        if pid == self.peer_id or pid in self.conns or pid in self.connecting:
            return
        self.connecting.add(pid)
        try:
            reader, writer = await asyncio.wait_for(
                asyncio.open_connection(peer_info["ip"], int(peer_info["port"])),
                timeout=5.0,
            )
            conn = PeerConnection(
                self,
                reader,
                writer,
                outbound=True,
                remote_hint_id=pid,
                remote_group=peer_info.get("group", "?"),
            )
            await conn.perform_handshake()
            if not self._register_connection(conn):
                await conn.close()
                return
            conn.start_writer()
            asyncio.create_task(conn.read_loop())
        except Exception:
            pass
        finally:
            self.connecting.discard(pid)

    def _register_connection(self, conn: PeerConnection) -> bool:
        pid = conn.remote_id
        if not pid or pid == self.peer_id:
            return False
        existing = self.conns.get(pid)
        if existing is not None and not existing.closed:
            # Lower peer_id keeps its outbound connection
            if (self.peer_id < pid and conn.outbound) or (self.peer_id > pid and not conn.outbound):
                asyncio.create_task(existing.close())
            else:
                return False
        self.conns[pid] = conn
        if pid in self.known_peers:
            conn.remote_group = self.known_peers[pid].get("group", conn.remote_group)
            if isinstance(conn.writer, ShapedWriter):
                conn.writer.cross_transit = is_cross_transit(self.group, conn.remote_group)
                conn.writer._update_mathis()
        self.telemetry.emit("event", name="connected", peer=pid, outbound=conn.outbound)
        dir_label = "outbound ->" if conn.outbound else "inbound <-"
        print(f"[{self.peer_id}] Connected to peer '{pid}' ({dir_label} {pid})", flush=True)
        return True

    def on_connection_closed(self, conn: PeerConnection) -> None:
        if conn.remote_id and self.conns.get(conn.remote_id) is conn:
            del self.conns[conn.remote_id]
            self.telemetry.emit("event", name="peer_lost", peer=conn.remote_id)
        conn.in_flight.clear()
        self._schedule_refill()

    def on_bitfield(self, conn: PeerConnection) -> None:
        self._fill_pipeline(conn)

    def on_have(self, conn: PeerConnection, index: int) -> None:
        self._fill_pipeline(conn)

    def on_request(self, conn: PeerConnection, index: int) -> None:
        if index not in self.storage.have:
            return
        data = self.storage.read_chunk(index)
        if self.corrupt_prob > 0 and random.random() < self.corrupt_prob and len(data) > 0:
            b = bytearray(data)
            b[0] ^= 0xFF
            data = bytes(b)
        conn.send_piece(index, data)

    def on_piece(self, conn: PeerConnection, index: int, data: bytes) -> None:
        if index in self.storage.have:
            self._fill_pipeline(conn)
            return
        ok = self.storage.verify_and_write(index, data)
        if ok:
            for c in list(self.conns.values()):
                c.send_have(index)
            have_cnt = len(self.storage.have)
            tot_cnt = self.manifest.num_chunks
            pct = (have_cnt / tot_cnt) * 100.0
            if self.storage.is_complete and self.role != "seed":
                self.completed_at = time.time()
                self.role = "seed"
                self.telemetry.emit("event", name="completed", completed_at=self.completed_at)
                print(f"[{self.peer_id}] Verified chunk {index} ({have_cnt}/{tot_cnt} - 100%). DOWNLOAD COMPLETE! Now seeding.", flush=True)
                asyncio.create_task(self._announce("completed"))
            else:
                print(f"[{self.peer_id}] Verified chunk {index} from '{conn.remote_id}' ({have_cnt}/{tot_cnt} - {pct:.1f}%)", flush=True)
                self._schedule_refill()
        else:
            self.hash_fail += 1
            self.rerequests += 1
            self.bad_sources.setdefault(index, set()).add(conn.remote_id)
            self.telemetry.emit("event", name="hash_fail", index=index, peer=conn.remote_id)
            self._schedule_refill()

    def delete_chunk(self, index: int) -> bool:
        ok = self.storage.delete_chunk(index)
        if ok:
            if self.role == "seed":
                self.role = "leecher"
            self._schedule_refill()
            return True
        return False

    def _schedule_refill(self) -> None:
        if self.storage.is_complete:
            return
        for c in list(self.conns.values()):
            self._fill_pipeline(c)

    def _fill_pipeline(self, conn: PeerConnection) -> None:
        if self.storage.is_complete or conn.closed:
            return
        in_flight_all = self._in_flight_all()
        all_conns = list(self.conns.values())
        while len(conn.in_flight) < self.cfg.peer.pipeline_depth:
            res = self.picker.pick_with_reason(
                conn=conn,
                all_conns=all_conns,
                have=self.storage.have,
                in_flight_all=in_flight_all,
                bad_sources=self.bad_sources,
            )
            if res is None:
                break
            chosen, reason, avail = res
            self.pending_pick_info[chosen] = {"reason": reason, "avail": avail}
            in_flight_all.add(chosen)
            conn.send_request(chosen)

    async def _telemetry_loop(self) -> None:
        while not self._stop_event.is_set():
            await asyncio.sleep(0.5)
            now = time.monotonic()
            dt = max(now - self._last_rate_t, 1e-3)
            up_rate = ((self.total_up_bytes - self._last_up_bytes) * 8.0) / dt
            down_rate = ((self.total_down_bytes - self._last_down_bytes) * 8.0) / dt
            self.up_rate_bps = up_rate
            self.down_rate_bps = down_rate
            self._last_up_bytes = self.total_up_bytes
            self._last_down_bytes = self.total_down_bytes
            self._last_rate_t = now

            conn_stats = []
            for pid, c in list(self.conns.items()):
                cu, cd = c.sample_rates()
                conn_stats.append({
                    "peer": pid,
                    "up_bytes": c.up_bytes,
                    "down_bytes": c.down_bytes,
                    "up_rate_bps": round(cu, 1),
                    "down_rate_bps": round(cd, 1),
                })

            self.telemetry.emit(
                "state",
                role=self.role,
                group=self.group,
                have_count=len(self.storage.have),
                num_chunks=self.manifest.num_chunks,
                bitfield_hex=self.storage.bitfield_hex(),
                up_bytes=self.total_up_bytes,
                down_bytes=self.total_down_bytes,
                up_rate_bps=round(up_rate, 1),
                down_rate_bps=round(down_rate, 1),
                hash_fail=self.hash_fail,
                rerequests=self.rerequests,
                conns=conn_stats,
            )

    async def _maintenance_loop(self) -> None:
        last_announce = time.monotonic()
        while not self._stop_event.is_set():
            await asyncio.sleep(1.0)
            now_m = time.monotonic()
            # Request timeouts
            for c in list(self.conns.values()):
                timed_out = [
                    idx
                    for idx, sent_t in c.in_flight.items()
                    if now_m - sent_t > self.cfg.peer.request_timeout
                ]
                for idx in timed_out:
                    c.in_flight.pop(idx, None)
                    self.rerequests += 1
                    self.telemetry.emit("event", name="rerequest", index=idx, peer=c.remote_id)
                if timed_out:
                    self._schedule_refill()

            # Poll control.json for live condition / corrupt_prob updates
            if self.control_path is not None and self.control_path.exists():
                try:
                    ctrl = json.loads(self.control_path.read_text(encoding="utf-8"))
                    self.corrupt_prob = float(ctrl.get("corrupt_prob", self.corrupt_prob))
                    if self.emulate_params:
                        new_rtt = float(ctrl.get("rtt_ms", self.emulate_params.get("rtt_ms", 0.0)))
                        new_loss = float(ctrl.get("loss_pct", self.emulate_params.get("loss_pct", 0.0)))
                        for c in list(self.conns.values()):
                            if isinstance(c.writer, ShapedWriter):
                                c.writer.update_condition(new_rtt, new_loss)
                except Exception:
                    pass

            # Reconnect / heartbeat
            if len(self.conns) < self.cfg.peer.min_connections:
                await self._announce("")
            if len(self.conns) < self.cfg.peer.max_connections and self.known_peers:
                for pid, info in list(self.known_peers.items()):
                    if len(self.conns) >= self.cfg.peer.max_connections:
                        break
                    if pid not in self.conns and pid not in self.connecting:
                        asyncio.create_task(self._connect_outbound(info))

            if now_m - last_announce >= self.cfg.tracker.announce_interval:
                last_announce = now_m
                await self._announce("")

    async def run(self) -> None:
        self._server = await asyncio.start_server(self._handle_inbound, self.bind_host, self.port)
        self.telemetry.emit("event", name="started", role=self.role, group=self.group, port=self.port)
        have_cnt = len(self.storage.have)
        tot_cnt = self.manifest.num_chunks
        print(f"[{self.peer_id}] Starting {self.role} on {self.bind_host}:{self.port} (group {self.group}, have {have_cnt}/{tot_cnt} chunks)", flush=True)
        await self._announce("started")

        if self.start_at > 0:
            delay = self.start_at - time.time()
            if delay > 0:
                await asyncio.sleep(delay)

        await self._announce("")
        for info in list(self.known_peers.values())[: self.cfg.peer.max_connections]:
            asyncio.create_task(self._connect_outbound(info))

        telem_task = asyncio.create_task(self._telemetry_loop())
        maint_task = asyncio.create_task(self._maintenance_loop())
        try:
            await self._stop_event.wait()
        except asyncio.CancelledError:
            pass
        finally:
            telem_task.cancel()
            maint_task.cancel()
            await self._announce("stopped")
            for c in list(self.conns.values()):
                await c.close()
            if self._server is not None:
                self._server.close()
                await self._server.wait_closed()
            self.telemetry.emit(
                "final",
                role=self.role,
                up_bytes=self.total_up_bytes,
                down_bytes=self.total_down_bytes,
                completed_at=self.completed_at,
                hash_fail=self.hash_fail,
                rerequests=self.rerequests,
            )
            self.telemetry.close()
            self.storage.close()
