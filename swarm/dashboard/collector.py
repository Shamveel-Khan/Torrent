"""Out-of-band JSONL telemetry collector and SSE event multiplexer."""

from __future__ import annotations

from collections import deque
import json
from pathlib import Path
import queue
import threading
import time
from typing import Any


class RunState:
    """In-memory folded state of the currently monitored run."""

    def __init__(self, run_id: str = "", run_meta: dict | None = None) -> None:
        self.run_id = run_id
        self.run_meta = run_meta or {}
        self.t0: float = float(self.run_meta.get("t0") or time.time())
        self.status: str = "idle"  # idle | running | finished
        self.nodes: dict[str, dict[str, Any]] = {}
        self.completed_nodes: dict[str, float] = {}
        self.killed_nodes: set[str] = set()
        self.series: deque[dict[str, Any]] = deque(maxlen=600)
        self.msg_ring: deque[dict[str, Any]] = deque(maxlen=1000)
        self.events: deque[dict[str, Any]] = deque(maxlen=300)
        self.tracker_peers: list[dict[str, Any]] = []
        self.chunk_sources: dict[str, dict[int, str]] = {}  # node -> {chunk_idx -> source_peer}
        self._last_series_t: float = 0.0

    def fold_record(self, rec: dict[str, Any]) -> tuple[str | None, dict[str, Any] | None]:
        """Fold one telemetry JSONL record. Returns (sse_kind, payload) if immediate push needed."""
        kind = rec.get("kind")
        node = rec.get("node", "?")
        t = float(rec.get("t", time.time()))
        t_rel = round(t - self.t0, 3)

        if kind == "state":
            self.nodes[node] = {
                "node": node,
                "role": rec.get("role", "leecher"),
                "group": rec.get("group", "?"),
                "have_count": int(rec.get("have_count", 0)),
                "num_chunks": int(rec.get("num_chunks", self.run_meta.get("num_chunks", 0))),
                "bitfield_hex": rec.get("bitfield_hex", ""),
                "up_bytes": int(rec.get("up_bytes", 0)),
                "down_bytes": int(rec.get("down_bytes", 0)),
                "up_rate_bps": float(rec.get("up_rate_bps", 0.0)),
                "down_rate_bps": float(rec.get("down_rate_bps", 0.0)),
                "hash_fail": int(rec.get("hash_fail", 0)),
                "rerequests": int(rec.get("rerequests", 0)),
                "conns": rec.get("conns", []),
                "killed": node in self.killed_nodes,
                "completed_at": self.completed_nodes.get(node),
            }
            if t - self._last_series_t >= 0.45:
                self._last_series_t = t
                self._append_series_point(t_rel)
            return None, None

        if kind == "msg":
            msg_item = {
                "t": t,
                "t_rel": t_rel,
                "node": node,
                "dir": rec.get("dir", ""),
                "peer": rec.get("peer", ""),
                "mtype": rec.get("mtype", ""),
                "index": rec.get("index"),
                "size": rec.get("size", 0),
            }
            self.msg_ring.append(msg_item)
            if msg_item["dir"] == "rx" and msg_item["mtype"] == "PIECE" and msg_item["index"] is not None:
                self.chunk_sources.setdefault(node, {})[int(msg_item["index"])] = str(msg_item["peer"])
            return "msg", msg_item

        if kind == "event":
            ev_name = rec.get("name", "")
            ev_item = {"t": t, "t_rel": t_rel, "node": node, **rec}
            self.events.append(ev_item)
            if ev_name == "completed":
                self.completed_nodes[node] = float(rec.get("completed_at") or t)
                if node in self.nodes:
                    self.nodes[node]["role"] = "seed"
                    self.nodes[node]["completed_at"] = self.completed_nodes[node]
            elif ev_name == "killed":
                self.killed_nodes.add(node)
                if node in self.nodes:
                    self.nodes[node]["killed"] = True
            return "event", ev_item

        if kind == "tracker":
            peers = rec.get("peers")
            if isinstance(peers, list):
                self.tracker_peers = peers
            return None, None

        if kind == "final":
            if rec.get("completed_at"):
                self.completed_nodes[node] = float(rec["completed_at"])
            return None, None

        return None, None

    def _append_series_point(self, t_rel: float) -> None:
        seed_up_bps = 0.0
        leecher_up_bps = 0.0
        agg_down_bps = 0.0
        seed_up_bytes = 0
        total_up_bytes = 0
        hash_fail = 0
        rerequests = 0

        for nid, st in self.nodes.items():
            if nid == "seed":
                seed_up_bps += st["up_rate_bps"]
                seed_up_bytes += st["up_bytes"]
            else:
                leecher_up_bps += st["up_rate_bps"]
                agg_down_bps += st["down_rate_bps"]
                hash_fail += st["hash_fail"]
                rerequests += st["rerequests"]
            total_up_bytes += st["up_bytes"]

        seed_share = (seed_up_bytes / total_up_bytes) if total_up_bytes > 0 else 1.0
        self.series.append({
            "t_rel": t_rel,
            "seed_up_mbps": round(seed_up_bps / 1_000_000.0, 3),
            "leecher_up_mbps": round(leecher_up_bps / 1_000_000.0, 3),
            "agg_up_mbps": round((seed_up_bps + leecher_up_bps) / 1_000_000.0, 3),
            "agg_down_mbps": round(agg_down_bps / 1_000_000.0, 3),
            "seed_share": round(seed_share, 4),
            "completed_count": len(self.completed_nodes),
            "hash_fail": hash_fail,
            "rerequests": rerequests,
        })

    def to_snapshot(self) -> dict[str, Any]:
        edges: list[dict[str, Any]] = []
        seen_edges: set[tuple[str, str]] = set()
        for nid, st in self.nodes.items():
            for c in st.get("conns", []):
                peer = c.get("peer")
                if not peer:
                    continue
                key = (nid, peer)
                if key not in seen_edges:
                    seen_edges.add(key)
                    edges.append({
                        "source": nid,
                        "target": peer,
                        "up_rate_bps": c.get("up_rate_bps", 0.0),
                        "down_rate_bps": c.get("down_rate_bps", 0.0),
                    })

        return {
            "run_id": self.run_id,
            "run_meta": self.run_meta,
            "status": self.status,
            "t0": self.t0,
            "elapsed_s": round(max(0.0, time.time() - self.t0), 2) if self.status == "running" else (
                self.series[-1]["t_rel"] if self.series else 0.0
            ),
            "nodes": self.nodes,
            "edges": edges,
            "completed_count": len(self.completed_nodes),
            "tracker_peers": self.tracker_peers,
            "series": list(self.series),
            "events": list(self.events)[-50:],
            "chunk_sources": self.chunk_sources,
        }


class TelemetryCollector:
    """Tails active run's telemetry/*.jsonl and pushes SSE updates to subscribers."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.state = RunState()
        self._telem_dir: Path | None = None
        self._offsets: dict[Path, int] = {}
        self._subscribers: list[queue.Queue[tuple[str, Any]]] = []
        self._msg_batch: list[dict[str, Any]] = []
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, daemon=True, name="telemetry-collector")
        self._thread.start()

    def subscribe(self) -> queue.Queue[tuple[str, Any]]:
        q: queue.Queue[tuple[str, Any]] = queue.Queue(maxsize=256)
        with self._lock:
            self._subscribers.append(q)
            snap = self.state.to_snapshot()
        q.put_nowait(("snapshot", snap))
        return q

    def unsubscribe(self, q: queue.Queue[tuple[str, Any]]) -> None:
        with self._lock:
            if q in self._subscribers:
                self._subscribers.remove(q)

    def set_active_run(self, run_id: str, run_dir: Path, run_meta: dict, status: str = "running") -> None:
        with self._lock:
            self.state = RunState(run_id=run_id, run_meta=run_meta)
            self.state.status = status
            self._telem_dir = run_dir / "telemetry"
            self._offsets.clear()
            self._msg_batch.clear()
            snap = self.state.to_snapshot()
        self._broadcast("snapshot", snap)

    def mark_finished(self) -> None:
        with self._lock:
            self.state.status = "finished"
            snap = self.state.to_snapshot()
        self._broadcast("snapshot", snap)

    def _broadcast(self, event_name: str, payload: Any) -> None:
        with self._lock:
            subs = list(self._subscribers)
        for q in subs:
            try:
                q.put_nowait((event_name, payload))
            except queue.Full:
                pass

    def _loop(self) -> None:
        last_snap_t = 0.0
        last_msg_t = 0.0
        while not self._stop.wait(0.2):
            now = time.monotonic()
            new_events: list[dict[str, Any]] = []
            with self._lock:
                tdir = self._telem_dir
                if tdir is not None and tdir.exists():
                    for p in sorted(tdir.glob("*.jsonl")):
                        off = self._offsets.get(p, 0)
                        try:
                            size = p.stat().st_size
                            if size <= off:
                                continue
                            with p.open("r", encoding="utf-8") as f:
                                f.seek(off)
                                chunk = f.read()
                                self._offsets[p] = f.tell()
                        except OSError:
                            continue
                        for line in chunk.splitlines():
                            if not line.strip():
                                continue
                            try:
                                rec = json.loads(line)
                            except json.JSONDecodeError:
                                continue
                            kind, payload = self.state.fold_record(rec)
                            if kind == "event" and payload is not None:
                                new_events.append(payload)
                            elif kind == "msg" and payload is not None:
                                self._msg_batch.append(payload)

                snap = self.state.to_snapshot() if now - last_snap_t >= 0.5 else None
                msgs = None
                if self._msg_batch and now - last_msg_t >= 0.2:
                    msgs = self._msg_batch[-100:]
                    self._msg_batch.clear()
                    last_msg_t = now

            for ev in new_events:
                self._broadcast("event", ev)
            if msgs:
                self._broadcast("msg", msgs)
            if snap is not None:
                last_snap_t = now
                self._broadcast("snapshot", snap)

    def stop(self) -> None:
        self._stop.set()
