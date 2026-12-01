"""Piece selection strategy: random-first then rarest-first with bad-source avoidance."""

from __future__ import annotations

import random
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from swarm.peer.conn import PeerConnection


class PiecePicker:
    """Selects the next chunk index to request from a specific peer connection."""

    def __init__(self, random_first_count: int = 4) -> None:
        self.random_first_count = random_first_count

    def pick_with_reason(
        self,
        conn: PeerConnection,
        all_conns: list[PeerConnection],
        have: set[int],
        in_flight_all: set[int],
        bad_sources: dict[int, set[str]],
    ) -> tuple[int, str, int] | None:
        """Choose a chunk index and return (index, reason, availability_count)."""
        candidates = [
            idx
            for idx in conn.remote_have
            if idx not in have
            and idx not in in_flight_all
            and conn.remote_id not in bad_sources.get(idx, ())
        ]
        if not candidates:
            candidates = [
                idx
                for idx in conn.remote_have
                if idx not in have and idx not in in_flight_all
            ]
        if not candidates:
            return None

        def _avail(idx: int) -> int:
            return sum(1 for c in all_conns if idx in c.remote_have)

        if len(have) < self.random_first_count:
            chosen = random.choice(candidates)
            return chosen, "random", _avail(chosen)

        # Rarest-first: count availability across all connected peers
        availability: dict[int, int] = {idx: _avail(idx) for idx in candidates}
        min_avail = min(availability.values())
        rarest = [idx for idx, cnt in availability.items() if cnt == min_avail]
        return random.choice(rarest), "rarest", min_avail

    def pick_for_connection(
        self,
        conn: PeerConnection,
        all_conns: list[PeerConnection],
        have: set[int],
        in_flight_all: set[int],
        bad_sources: dict[int, set[str]],
    ) -> int | None:
        """Choose a chunk index that `conn` has, we lack, and is not in flight."""
        res = self.pick_with_reason(conn, all_conns, have, in_flight_all, bad_sources)
        return res[0] if res is not None else None
