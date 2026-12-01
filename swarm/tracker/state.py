"""In-memory swarm table with thread-safe announce and heartbeat expiry."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import random
import threading
import time


@dataclass(slots=True)
class PeerEntry:
    peer_id: str
    ip: str
    port: int
    group: str
    role: str  # "seed" | "leecher"
    last_seen: float
    uploaded: int
    downloaded: int
    left: int
    bitfield: str = ""

    def to_public_dict(self) -> dict:
        return {
            "peer_id": self.peer_id,
            "ip": self.ip,
            "port": self.port,
            "group": self.group,
            "role": self.role,
        }

    def to_full_dict(self) -> dict:
        return asdict(self)


class SwarmTable:
    """Thread-safe tracker table: file_id -> {peer_id -> PeerEntry}."""

    def __init__(self, announce_interval: int, peer_timeout: int, max_peers_returned: int) -> None:
        self.announce_interval = announce_interval
        self.peer_timeout = peer_timeout
        self.max_peers_returned = max_peers_returned
        self._lock = threading.Lock()
        self._swarms: dict[str, dict[str, PeerEntry]] = {}

    def announce(
        self,
        *,
        file_id: str,
        peer_id: str,
        ip: str,
        port: int,
        group: str,
        event: str,
        uploaded: int,
        downloaded: int,
        left: int,
        bitfield: str = "",
    ) -> tuple[dict, list[dict]]:
        """Update peer entry and return (response_dict, swarm_snapshot)."""
        now = time.time()
        with self._lock:
            table = self._swarms.setdefault(file_id, {})
            if event == "stopped":
                table.pop(peer_id, None)
            else:
                role = "seed" if (event == "completed" or left == 0) else "leecher"
                table[peer_id] = PeerEntry(
                    peer_id=peer_id,
                    ip=ip,
                    port=port,
                    group=group,
                    role=role,
                    last_seen=now,
                    uploaded=uploaded,
                    downloaded=downloaded,
                    left=left,
                    bitfield=bitfield,
                )

            complete = sum(1 for p in table.values() if p.role == "seed")
            incomplete = sum(1 for p in table.values() if p.role != "seed")
            others = [p.to_public_dict() for pid, p in table.items() if pid != peer_id]
            if len(others) > self.max_peers_returned:
                others = random.sample(others, self.max_peers_returned)

            snapshot = [p.to_full_dict() for p in table.values()]

        resp = {
            "interval": self.announce_interval,
            "complete": complete,
            "incomplete": incomplete,
            "peers": others,
        }
        return resp, snapshot

    def expire_stale(self) -> list[tuple[str, str]]:
        """Remove peers silent longer than peer_timeout. Returns [(file_id, peer_id)]."""
        now = time.time()
        expired: list[tuple[str, str]] = []
        with self._lock:
            for file_id, table in list(self._swarms.items()):
                for pid, entry in list(table.items()):
                    if now - entry.last_seen > self.peer_timeout:
                        del table[pid]
                        expired.append((file_id, pid))
        return expired

    def snapshot_all(self) -> dict[str, list[dict]]:
        with self._lock:
            return {
                fid: [p.to_full_dict() for p in table.values()]
                for fid, table in self._swarms.items()
            }
