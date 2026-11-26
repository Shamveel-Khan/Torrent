"""Per-peer TCP connection: handshake, single-writer queue, read loop, telemetry."""

from __future__ import annotations

import asyncio
import time
from typing import TYPE_CHECKING, Any

from swarm.common.protocol import (
    MSG_NAMES,
    MsgType,
    ProtocolError,
    decode_handshake,
    decode_have,
    decode_piece,
    decode_request,
    encode_bitfield,
    encode_handshake,
    encode_have,
    encode_piece,
    encode_request,
    read_frame,
)
from swarm.peer.storage import PieceStorage
from swarm.peer.throttle import ShapedWriter, is_cross_transit

if TYPE_CHECKING:
    from swarm.peer.node import PeerNode


class PeerConnection:
    """Manages one bidirectional TCP connection to a remote peer."""

    def __init__(
        self,
        node: PeerNode,
        reader: asyncio.StreamReader,
        writer: Any,
        outbound: bool,
        remote_hint_id: str | None = None,
        remote_group: str = "?",
    ) -> None:
        self.node = node
        self.reader = reader
        self._raw_writer = writer
        if node.emulate_params:
            cross = is_cross_transit(node.group, remote_group)
            self.writer: Any = ShapedWriter(
                writer,
                rtt_ms=float(node.emulate_params.get("rtt_ms", 0.0)),
                loss_pct=float(node.emulate_params.get("loss_pct", 0.0)),
                cross_transit=cross,
            )
        else:
            self.writer = writer
        self.outbound = outbound
        self.remote_id: str = remote_hint_id or ""
        self.remote_group: str = remote_group
        self.remote_have: set[int] = set()
        self.in_flight: dict[int, float] = {}  # chunk_index -> sent_monotonic
        self.send_queue: asyncio.Queue[tuple[bytes, int, int, int | None] | None] = asyncio.Queue()
        self.closed = False

        self.up_bytes = 0
        self.down_bytes = 0
        self._last_up_bytes = 0
        self._last_down_bytes = 0
        self._last_rate_t = time.monotonic()
        self.up_rate_bps = 0.0
        self.down_rate_bps = 0.0

        self._writer_task: asyncio.Task | None = None

    def start_writer(self) -> None:
        self._writer_task = asyncio.create_task(self._write_loop())

    def sample_rates(self) -> tuple[float, float]:
        now = time.monotonic()
        dt = max(now - self._last_rate_t, 1e-3)
        self.up_rate_bps = ((self.up_bytes - self._last_up_bytes) * 8.0) / dt
        self.down_rate_bps = ((self.down_bytes - self._last_down_bytes) * 8.0) / dt
        self._last_up_bytes = self.up_bytes
        self._last_down_bytes = self.down_bytes
        self._last_rate_t = now
        return self.up_rate_bps, self.down_rate_bps

    def enqueue(self, frame: bytes, mtype: int, payload_bytes: int = 0, index: int | None = None) -> None:
        if not self.closed:
            self.send_queue.put_nowait((frame, mtype, payload_bytes, index))

    def send_request(self, index: int) -> None:
        self.in_flight[index] = time.monotonic()
        self.enqueue(encode_request(index), MsgType.REQUEST, 0, index)

    def send_piece(self, index: int, data: bytes) -> None:
        self.enqueue(encode_piece(index, data), MsgType.PIECE, len(data), index)

    def send_have(self, index: int) -> None:
        self.enqueue(encode_have(index), MsgType.HAVE, 0, index)

    async def _write_loop(self) -> None:
        try:
            while not self.closed:
                item = await self.send_queue.get()
                if item is None:
                    break
                frame, mtype, payload_bytes, index = item
                if mtype == MsgType.PIECE and self.node.upload_bucket is not None:
                    await self.node.upload_bucket.consume(payload_bytes)
                self.writer.write(frame)
                await self.writer.drain()
                if mtype == MsgType.PIECE:
                    self.up_bytes += payload_bytes
                    self.node.total_up_bytes += payload_bytes
                self.node.telemetry.emit(
                    "msg",
                    dir="tx",
                    peer=self.remote_id or "?",
                    mtype=MSG_NAMES.get(mtype, str(mtype)),
                    index=index,
                    size=len(frame),
                )
        except (asyncio.CancelledError, ConnectionError, OSError):
            pass
        finally:
            await self.close()

    async def perform_handshake(self) -> bool:
        max_len = self.node.manifest.chunk_size + 64
        hs = encode_handshake(self.node.manifest.file_id_bytes, self.node.peer_id)
        self.writer.write(hs)
        await self.writer.drain()
        self.node.telemetry.emit(
            "msg",
            dir="tx",
            peer=self.remote_id or "?",
            mtype="HANDSHAKE",
            index=None,
            size=len(hs),
        )

        mtype, payload = await asyncio.wait_for(read_frame(self.reader, max_len), timeout=10.0)
        if mtype != MsgType.HANDSHAKE:
            raise ProtocolError(f"Expected HANDSHAKE, got {mtype}")
        fid_bytes, remote_pid = decode_handshake(payload)
        if fid_bytes != self.node.manifest.file_id_bytes:
            raise ProtocolError("Manifest file_id mismatch")
        self.remote_id = remote_pid
        self.node.telemetry.emit(
            "msg",
            dir="rx",
            peer=self.remote_id,
            mtype="HANDSHAKE",
            index=None,
            size=len(payload) + 5,
        )
        self.node.telemetry.emit("event", name="handshake", peer=self.remote_id, outbound=self.outbound)

        # Exchange BITFIELD immediately
        bf_frame = encode_bitfield(self.node.storage.bitfield_bytes())
        self.writer.write(bf_frame)
        await self.writer.drain()
        self.node.telemetry.emit(
            "msg",
            dir="tx",
            peer=self.remote_id,
            mtype="BITFIELD",
            index=None,
            size=len(bf_frame),
        )
        return True

    async def read_loop(self) -> None:
        max_len = self.node.manifest.chunk_size + 64
        try:
            while not self.closed:
                mtype, payload = await read_frame(self.reader, max_len)
                if mtype is None:
                    continue
                self.node.telemetry.emit(
                    "msg",
                    dir="rx",
                    peer=self.remote_id,
                    mtype=MSG_NAMES.get(mtype, str(mtype)),
                    index=None,
                    size=len(payload) + 5,
                )
                if mtype == MsgType.BITFIELD:
                    self.remote_have = PieceStorage.decode_bitfield(payload, self.node.manifest.num_chunks)
                    self.node.on_bitfield(self)
                elif mtype == MsgType.HAVE:
                    idx = decode_have(payload)
                    self.remote_have.add(idx)
                    self.node.on_have(self, idx)
                elif mtype == MsgType.REQUEST:
                    idx = decode_request(payload)
                    self.node.on_request(self, idx)
                elif mtype == MsgType.PIECE:
                    idx, data = decode_piece(payload)
                    self.down_bytes += len(data)
                    self.node.total_down_bytes += len(data)
                    self.in_flight.pop(idx, None)
                    self.node.on_piece(self, idx, data)
        except (asyncio.IncompleteReadError, ConnectionError, ProtocolError, asyncio.CancelledError, OSError):
            pass
        finally:
            await self.close()

    async def close(self) -> None:
        if self.closed:
            return
        self.closed = True
        try:
            self.send_queue.put_nowait(None)
        except Exception:
            pass
        if self._writer_task is not None and not self._writer_task.done():
            self._writer_task.cancel()
        try:
            self.writer.close()
        except Exception:
            pass
        self.node.on_connection_closed(self)
