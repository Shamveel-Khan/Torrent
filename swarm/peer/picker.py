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

    def pick_for_connection(
        self,
        conn: PeerConnection,
        all_conns: list[PeerConnection],
        have: set[int],
        in_flight_all: set[int],
        bad_sources: dict[int, set[str]],
    ) -> int | None:
        """Choose a chunk index that `conn` has, we lack, and is not in flight."""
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

        if len(have) < self.random_first_count:
            return random.choice(candidates)

        # Rarest-first: count availability across all connected peers
        availability: dict[int, int] = {}
        for idx in candidates:
            count = 0
            for c in all_conns:
                if idx in c.remote_have:
                    count += 1
            availability[idx] = count

        min_avail = min(availability.values())
        rarest = [idx for idx, cnt in availability.items() if cnt == min_avail]
        return random.choice(rarest)
