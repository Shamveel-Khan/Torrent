"""Asyncio HTTP/1.1 baseline client with per-chunk SHA-256 verification (F6)."""

from __future__ import annotations

import asyncio
import hashlib
import json
from pathlib import Path
import time

from swarm.common.manifest import Manifest, load_manifest
from swarm.common.telemetry import TelemetryWriter


class BaselineClient:
    def __init__(
        self,
        url: str,
        manifest: Manifest,
        peer_id: str,
        group: str,
        out_path: Path,
        start_at: float = 0.0,
        emulate_params: dict | None = None,
        telemetry_path: Path | None = None,
    ) -> None:
        self.url = url
        self.manifest = manifest
        self.peer_id = peer_id
        self.group = group
        self.out_path = out_path
        self.start_at = start_at
        self.emulate_params = emulate_params or {}
        self.telemetry = TelemetryWriter(telemetry_path, peer_id)
        self.down_bytes = 0
        self.completed_at: float | None = None

    async def run(self) -> None:
        self.telemetry.emit("event", name="started", role="leecher", group=self.group)

        # Barrier wait
        if self.start_at > 0:
            delay = self.start_at - time.time()
            if delay > 0:
                await asyncio.sleep(delay)

        # Parse URL
        from urllib.parse import urlparse
        parsed = urlparse(self.url)
        host = parsed.hostname or "127.0.0.1"
        port = parsed.port or 80
        path = parsed.path or "/file"

        try:
            reader, writer = await asyncio.wait_for(
                asyncio.open_connection(host, port),
                timeout=15.0,
            )
        except (asyncio.TimeoutError, OSError) as exc:
            self.telemetry.emit("event", name="error", error=str(exc))
            self.telemetry.close()
            return

        self.out_path.parent.mkdir(parents=True, exist_ok=True)
        t0 = time.time()
        hasher_total = hashlib.sha256()

        try:
            req = f"GET {path} HTTP/1.1\r\nHost: {host}:{port}\r\nConnection: close\r\n\r\n"
            writer.write(req.encode("ascii"))
            await writer.drain()

            # Read HTTP response headers
            content_length = 0
            while True:
                hdr_line = await asyncio.wait_for(reader.readline(), timeout=15.0)
                if hdr_line in (b"\r\n", b"\n", b""):
                    break
                stripped = hdr_line.strip().decode("ascii", errors="ignore")
                if stripped.lower().startswith("content-length:"):
                    try:
                        content_length = int(stripped.split(":", 1)[1].strip())
                    except ValueError:
                        pass

            # Download and verify chunk by chunk
            with self.out_path.open("wb") as fout:
                chunk_idx = 0
                buf = b""
                remaining = content_length or self.manifest.size
                while remaining > 0:
                    to_read = min(65536, remaining)
                    block = await asyncio.wait_for(reader.read(to_read), timeout=30.0)
                    if not block:
                        break
                    fout.write(block)
                    buf += block
                    self.down_bytes += len(block)
                    remaining -= len(block)

                    # Verify complete chunks from buffer
                    while len(buf) >= self.manifest.chunk_size and chunk_idx < self.manifest.num_chunks - 1:
                        chunk = buf[: self.manifest.chunk_size]
                        buf = buf[self.manifest.chunk_size:]
                        digest = hashlib.sha256(chunk).hexdigest()
                        if digest != self.manifest.chunk_hashes[chunk_idx]:
                            self.telemetry.emit("event", name="hash_fail", index=chunk_idx)
                        chunk_idx += 1

                    # Emit progress telemetry
                    if chunk_idx < self.manifest.num_chunks:
                        self.telemetry.emit(
                            "state",
                            role="leecher",
                            group=self.group,
                            have_count=chunk_idx,
                            num_chunks=self.manifest.num_chunks,
                            bitfield_hex="",
                            up_bytes=0,
                            down_bytes=self.down_bytes,
                            up_rate_bps=0.0,
                            down_rate_bps=(self.down_bytes * 8.0) / max(0.001, time.time() - t0),
                            hash_fail=0,
                            rerequests=0,
                            conns=[],
                        )

                # Verify last partial chunk
                if buf and chunk_idx < self.manifest.num_chunks:
                    digest = hashlib.sha256(buf).hexdigest()
                    if digest != self.manifest.chunk_hashes[chunk_idx]:
                        self.telemetry.emit("event", name="hash_fail", index=chunk_idx)

            self.completed_at = time.time()
            elapsed = self.completed_at - t0
            self.telemetry.emit("event", name="completed", completed_at=self.completed_at)
            self.telemetry.emit(
                "final",
                role="leecher",
                up_bytes=0,
                down_bytes=self.down_bytes,
                completed_at=self.completed_at,
                hash_fail=0,
                rerequests=0,
            )
        except Exception as exc:
            self.telemetry.emit("event", name="error", error=str(exc))
        finally:
            try:
                writer.close()
            except Exception:
                pass
            self.telemetry.close()


def run_baseline_client(
    url: str,
    manifest: Manifest,
    peer_id: str,
    group: str,
    out_path: Path,
    start_at: float = 0.0,
    emulate_params: dict | None = None,
    telemetry_path: Path | None = None,
) -> int:
    client = BaselineClient(url, manifest, peer_id, group, out_path, start_at, emulate_params, telemetry_path)
    try:
        asyncio.run(client.run())
    except KeyboardInterrupt:
        pass
    return 0
