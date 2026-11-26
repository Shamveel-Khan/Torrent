"""Binary wire protocol framing, message codecs, and async frame reader."""

from __future__ import annotations

import asyncio
from enum import IntEnum
import struct


PSTR = b"P2PSWARM1"  # 9 bytes
HANDSHAKE_LEN = 9 + 32 + 20  # 61 bytes


class MsgType(IntEnum):
    HANDSHAKE = 0
    BITFIELD = 1
    REQUEST = 2
    PIECE = 3
    HAVE = 4
    CHOKE = 5
    UNCHOKE = 6


MSG_NAMES = {m.value: m.name for m in MsgType}


class ProtocolError(Exception):
    """Raised when a peer sends an invalid or oversized frame."""


def pack_frame(mtype: MsgType | int, payload: bytes = b"") -> bytes:
    """Pack [4B big-endian length][1B type][payload] where length = 1 + len(payload)."""
    length = 1 + len(payload)
    return struct.pack("!IB", length, int(mtype)) + payload


def encode_keepalive() -> bytes:
    return struct.pack("!I", 0)


def encode_handshake(file_id_bytes: bytes, peer_id: str) -> bytes:
    if len(file_id_bytes) != 32:
        raise ValueError("file_id_bytes must be 32 bytes")
    pid_bytes = peer_id.encode("ascii", errors="replace")[:20].ljust(20, b"\x00")
    return pack_frame(MsgType.HANDSHAKE, PSTR + file_id_bytes + pid_bytes)


def decode_handshake(payload: bytes) -> tuple[bytes, str]:
    if len(payload) != HANDSHAKE_LEN:
        raise ProtocolError(f"Invalid handshake length: {len(payload)}")
    pstr = payload[:9]
    if pstr != PSTR:
        raise ProtocolError(f"Invalid protocol string: {pstr!r}")
    file_id_bytes = payload[9:41]
    peer_id = payload[41:61].rstrip(b"\x00").decode("ascii", errors="replace")
    return file_id_bytes, peer_id


def encode_bitfield(bitfield: bytes) -> bytes:
    return pack_frame(MsgType.BITFIELD, bitfield)


def encode_request(index: int) -> bytes:
    return pack_frame(MsgType.REQUEST, struct.pack("!I", index))


def decode_request(payload: bytes) -> int:
    if len(payload) != 4:
        raise ProtocolError(f"Invalid REQUEST payload length: {len(payload)}")
    return struct.unpack("!I", payload)[0]


def encode_piece(index: int, data: bytes) -> bytes:
    return pack_frame(MsgType.PIECE, struct.pack("!I", index) + data)


def decode_piece(payload: bytes) -> tuple[int, bytes]:
    if len(payload) < 4:
        raise ProtocolError(f"Invalid PIECE payload length: {len(payload)}")
    index = struct.unpack("!I", payload[:4])[0]
    return index, payload[4:]


def encode_have(index: int) -> bytes:
    return pack_frame(MsgType.HAVE, struct.pack("!I", index))


def decode_have(payload: bytes) -> int:
    if len(payload) != 4:
        raise ProtocolError(f"Invalid HAVE payload length: {len(payload)}")
    return struct.unpack("!I", payload)[0]


async def read_frame(reader: asyncio.StreamReader, max_frame_len: int) -> tuple[int | None, bytes]:
    """Read one frame. Returns (None, b'') for keep-alive, or (mtype, payload)."""
    header = await reader.readexactly(4)
    (length,) = struct.unpack("!I", header)
    if length == 0:
        return None, b""
    if length > max_frame_len:
        raise ProtocolError(f"Frame length {length} exceeds max {max_frame_len}")
    body = await reader.readexactly(length)
    return body[0], body[1:]
