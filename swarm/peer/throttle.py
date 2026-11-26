"""Application-layer traffic shaping for the emulation backend."""

from __future__ import annotations

import asyncio
from collections import deque
import time

from swarm.common.theory import mathis_throughput_bps


def is_cross_transit(group_a: str, group_b: str) -> bool:
    """Return True if traffic between group_a and group_b crosses the R1-R2 transit link."""
    pair = {group_a, group_b}
    return pair == {"A", "C"} or pair == {"B", "C"}


class TokenBucket:
    """Async token bucket rate limiter shared across a node's outgoing PIECE payloads."""

    def __init__(self, rate_mbps: float) -> None:
        self.rate_bps = max(rate_mbps, 0.1) * 1_000_000.0
        self.rate_Bps = self.rate_bps / 8.0
        self.capacity = max(524288.0, self.rate_Bps * 0.5)
        self.tokens = self.capacity
        self.last_t = time.monotonic()
        self._lock = asyncio.Lock()

    def set_rate_mbps(self, rate_mbps: float) -> None:
        self.rate_bps = max(rate_mbps, 0.1) * 1_000_000.0
        self.rate_Bps = self.rate_bps / 8.0
        self.capacity = max(524288.0, self.rate_Bps * 0.5)

    async def consume(self, num_bytes: int) -> None:
        if num_bytes <= 0:
            return
        async with self._lock:
            while True:
                now = time.monotonic()
                elapsed = now - self.last_t
                self.last_t = now
                self.tokens = min(self.capacity, self.tokens + elapsed * self.rate_Bps)
                if self.tokens >= num_bytes:
                    self.tokens -= num_bytes
                    return
                deficit = num_bytes - self.tokens
                wait_s = deficit / self.rate_Bps
                await asyncio.sleep(min(wait_s, 0.25))


class ShapedWriter:
    """Order-preserving per-connection delay queue (rtt/2) + Mathis loss cap."""

    def __init__(
        self,
        writer: asyncio.StreamWriter,
        rtt_ms: float = 0.0,
        loss_pct: float = 0.0,
        cross_transit: bool = False,
    ) -> None:
        self._writer = writer
        self.rtt_ms = rtt_ms
        self.loss_pct = loss_pct
        self.cross_transit = cross_transit
        self._queue: deque[tuple[float, bytes]] = deque()
        self._event = asyncio.Event()
        self._closed = False
        self._mathis_bucket: TokenBucket | None = None
        self._update_mathis()
        self._task = asyncio.create_task(self._sender_loop())

    def update_condition(self, rtt_ms: float, loss_pct: float) -> None:
        self.rtt_ms = rtt_ms
        self.loss_pct = loss_pct
        self._update_mathis()

    def _update_mathis(self) -> None:
        if self.cross_transit and self.loss_pct > 0:
            bps = mathis_throughput_bps(self.rtt_ms, self.loss_pct)
            mbps = bps / 1_000_000.0
            if self._mathis_bucket is None:
                self._mathis_bucket = TokenBucket(mbps)
            else:
                self._mathis_bucket.set_rate_mbps(mbps)
        else:
            self._mathis_bucket = None

    def write(self, data: bytes) -> None:
        if self._closed:
            return
        delay_s = (self.rtt_ms / 2000.0) if self.cross_transit and self.rtt_ms > 0 else 0.0
        release_t = time.monotonic() + delay_s
        self._queue.append((release_t, data))
        self._event.set()

    async def drain(self) -> None:
        # Yield briefly to allow queue processing; underlying drain happens in sender loop
        await asyncio.sleep(0)

    async def _sender_loop(self) -> None:
        try:
            while not self._closed:
                if not self._queue:
                    self._event.clear()
                    await self._event.wait()
                    continue
                release_t, data = self._queue.popleft()
                wait_s = release_t - time.monotonic()
                if wait_s > 0:
                    await asyncio.sleep(wait_s)
                if self._mathis_bucket is not None:
                    await self._mathis_bucket.consume(len(data))
                self._writer.write(data)
                await self._writer.drain()
        except (asyncio.CancelledError, ConnectionError, OSError):
            pass

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        self._event.set()
        if not self._task.done():
            self._task.cancel()
        try:
            self._writer.close()
        except Exception:
            pass
