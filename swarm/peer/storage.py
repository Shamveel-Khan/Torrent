"""File-backed piece storage with bitfield tracking and SHA-256 verification."""

from __future__ import annotations

import hashlib
import math
from pathlib import Path

from swarm.common.manifest import Manifest


class PieceStorage:
    """Manages chunk storage on disk and tracks owned chunks."""

    def __init__(self, manifest: Manifest, file_path: Path, is_seed: bool) -> None:
        self.manifest = manifest
        self.file_path = file_path
        self.num_chunks = manifest.num_chunks
        self.chunk_size = manifest.chunk_size
        self.bitfield_len = math.ceil(self.num_chunks / 8)
        self.have: set[int] = set()

        if is_seed:
            if not self.file_path.exists():
                raise FileNotFoundError(f"Seed file not found: {self.file_path}")
            self.have = set(range(self.num_chunks))
            self._fp = self.file_path.open("rb")
        else:
            self.file_path.parent.mkdir(parents=True, exist_ok=True)
            with self.file_path.open("wb") as f:
                if manifest.size > 0:
                    f.seek(manifest.size - 1)
                    f.write(b"\x00")
            self._fp = self.file_path.open("r+b")

    @property
    def is_complete(self) -> bool:
        return len(self.have) == self.num_chunks

    @property
    def bytes_left(self) -> int:
        if self.is_complete:
            return 0
        have_bytes = sum(self.manifest.chunk_length(i) for i in self.have)
        return max(0, self.manifest.size - have_bytes)

    def read_chunk(self, index: int) -> bytes:
        if index not in self.have:
            raise KeyError(f"Chunk {index} not owned")
        length = self.manifest.chunk_length(index)
        self._fp.seek(index * self.chunk_size)
        return self._fp.read(length)

    def verify_and_write(self, index: int, data: bytes) -> bool:
        expected_len = self.manifest.chunk_length(index)
        if len(data) != expected_len:
            return False
        digest = hashlib.sha256(data).hexdigest()
        if digest != self.manifest.chunk_hashes[index]:
            return False
        if index not in self.have:
            self._fp.seek(index * self.chunk_size)
            self._fp.write(data)
            self._fp.flush()
            self.have.add(index)
        return True

    def bitfield_bytes(self) -> bytes:
        buf = bytearray(self.bitfield_len)
        for idx in self.have:
            buf[idx // 8] |= 1 << (7 - (idx % 8))
        return bytes(buf)

    def bitfield_hex(self) -> str:
        return self.bitfield_bytes().hex()

    @staticmethod
    def decode_bitfield(data: bytes, num_chunks: int) -> set[int]:
        owned: set[int] = set()
        for idx in range(num_chunks):
            byte_i = idx // 8
            if byte_i < len(data) and (data[byte_i] & (1 << (7 - (idx % 8)))):
                owned.add(idx)
        return owned

    def delete_chunk(self, index: int) -> bool:
        if index not in self.have:
            return False
        self.have.remove(index)
        if self._fp is not None and not self._fp.closed:
            try:
                if getattr(self._fp, "mode", "") == "rb":
                    self._fp.close()
                    self._fp = self.file_path.open("r+b")
                self._fp.seek(index * self.chunk_size)
                self._fp.write(b"\x00" * self.manifest.chunk_length(index))
                self._fp.flush()
            except Exception:
                pass
        return True

    def close(self) -> None:
        if self._fp is not None:
            self._fp.close()
            self._fp = None
