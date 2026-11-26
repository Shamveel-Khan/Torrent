"""Asyncio HTTP/1.1 file server for the client-server baseline (F6)."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
import time

from swarm.common.telemetry import TelemetryWriter


CHUNK_SIZE = 65536  # 64 KiB write buffers


class BaselineServer:
    def __init__(
        self,
        file_path: Path,
        bind_host: str,
        port: int,
        upload_rate_mbps: float | None = None,
        telemetry_path: Path | None = None,
    ) -> None:
        self.file_path = file_path
        self.bind_host = bind_host
        self.port = port
        self.telemetry = TelemetryWriter(telemetry_path, "seed")
        self._stop = asyncio.Event()
        self._server: asyncio.AbstractServer | None = None
        self.total_up_bytes = 0
        self._client_count = 0

        self._upload_bucket = None
        if upload_rate_mbps:
            # Import here to avoid circular imports
            from swarm.peer.throttle import TokenBucket
            self._upload_bucket = TokenBucket(upload_rate_mbps)

    async def _handle(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        self._client_count += 1
        peer = writer.get_extra_info("peername", ("?", 0))
        self.telemetry.emit("event", name="client_connected", peer=f"{peer[0]}:{peer[1]}")
        try:
            # Read the HTTP request (simple: ignore headers after first line)
            line = await asyncio.wait_for(reader.readline(), timeout=10.0)
            if not line:
                return
            # Drain remaining headers
            while True:
                hdr = await asyncio.wait_for(reader.readline(), timeout=5.0)
                if hdr in (b"\r\n", b"\n", b""):
                    break

            file_size = self.file_path.stat().st_size
            resp_header = (
                f"HTTP/1.1 200 OK\r\n"
                f"Content-Type: application/octet-stream\r\n"
                f"Content-Length: {file_size}\r\n"
                f"Connection: close\r\n\r\n"
            ).encode("ascii")
            writer.write(resp_header)
            await writer.drain()

            sent = 0
            with self.file_path.open("rb") as f:
                while True:
                    block = f.read(CHUNK_SIZE)
                    if not block:
                        break
                    if self._upload_bucket:
                        await self._upload_bucket.consume(len(block))
                    writer.write(block)
                    await writer.drain()
                    sent += len(block)
                    self.total_up_bytes += len(block)

            self.telemetry.emit(
                "state",
                role="seed",
                group="A",
                have_count=1,
                num_chunks=1,
                bitfield_hex="ff",
                up_bytes=self.total_up_bytes,
                down_bytes=0,
                up_rate_bps=0.0,
                down_rate_bps=0.0,
                hash_fail=0,
                rerequests=0,
                conns=[],
            )
        except (asyncio.TimeoutError, asyncio.IncompleteReadError, ConnectionError, OSError):
            pass
        finally:
            self._client_count -= 1
            try:
                writer.close()
            except Exception:
                pass

    async def run(self) -> None:
        self._server = await asyncio.start_server(self._handle, self.bind_host, self.port)
        self.telemetry.emit("event", name="started", port=self.port)
        try:
            await self._stop.wait()
        except asyncio.CancelledError:
            pass
        finally:
            if self._server:
                self._server.close()
                await self._server.wait_closed()
            self.telemetry.emit(
                "final",
                role="seed",
                up_bytes=self.total_up_bytes,
                down_bytes=0,
                completed_at=None,
                hash_fail=0,
                rerequests=0,
            )
            self.telemetry.close()


def run_baseline_server(
    file_path: Path,
    bind_host: str = "0.0.0.0",
    port: int = 6881,
    emulate_params: dict | None = None,
    telemetry_path: Path | None = None,
) -> int:
    rate = float((emulate_params or {}).get("rate_mbps", 0)) or None
    server = BaselineServer(file_path, bind_host, port, upload_rate_mbps=rate, telemetry_path=telemetry_path)
    try:
        asyncio.run(server.run())
    except KeyboardInterrupt:
        pass
    return 0
