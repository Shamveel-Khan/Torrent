"""Deterministic test file generation and JSON manifest utilities."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import random


@dataclass(slots=True)
class Manifest:
    name: str
    size: int
    chunk_size: int
    num_chunks: int
    chunk_hashes: list[str]
    file_id: str  # 64-char hex sha256 of canonical JSON

    @property
    def file_id_bytes(self) -> bytes:
        return bytes.fromhex(self.file_id)

    def chunk_length(self, index: int) -> int:
        if index < 0 or index >= self.num_chunks:
            raise IndexError(f"Chunk index out of range: {index}")
        if index == self.num_chunks - 1:
            rem = self.size % self.chunk_size
            return rem if rem != 0 else self.chunk_size
        return self.chunk_size


def canonical_manifest_bytes(raw: dict) -> bytes:
    """Return canonical UTF-8 JSON bytes for manifest hashing."""
    payload = {
        "name": raw["name"],
        "size": raw["size"],
        "chunk_size": raw["chunk_size"],
        "num_chunks": raw["num_chunks"],
        "chunk_hashes": raw["chunk_hashes"],
    }
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")


def manifest_hash(raw: dict) -> str:
    """Compute SHA-256 hex digest of canonical manifest JSON."""
    return hashlib.sha256(canonical_manifest_bytes(raw)).hexdigest()


def make_file_and_manifest(
    size_mb: int,
    chunk_size: int,
    seed_value: int,
    out_dir: Path,
) -> tuple[Path, Path, Manifest]:
    """Generate deterministic binary file and its JSON manifest."""
    out_dir.mkdir(parents=True, exist_ok=True)
    total_bytes = size_mb * 1024 * 1024
    bin_name = f"file_{size_mb}mb.bin"
    bin_path = out_dir / bin_name
    manifest_path = out_dir / f"file_{size_mb}mb.manifest.json"

    rng = random.Random(seed_value)
    chunk_hashes: list[str] = []
    remaining = total_bytes

    with bin_path.open("wb") as f:
        while remaining > 0:
            to_write = min(chunk_size, remaining)
            block = rng.randbytes(to_write)
            f.write(block)
            chunk_hashes.append(hashlib.sha256(block).hexdigest())
            remaining -= to_write

    raw = {
        "name": bin_name,
        "size": total_bytes,
        "chunk_size": chunk_size,
        "num_chunks": len(chunk_hashes),
        "chunk_hashes": chunk_hashes,
    }
    manifest_path.write_text(json.dumps(raw, indent=2) + "\n", encoding="utf-8")
    fid = manifest_hash(raw)
    manifest = Manifest(
        name=raw["name"],
        size=raw["size"],
        chunk_size=raw["chunk_size"],
        num_chunks=raw["num_chunks"],
        chunk_hashes=raw["chunk_hashes"],
        file_id=fid,
    )
    return bin_path, manifest_path, manifest


def load_manifest(path: Path) -> Manifest:
    """Load and validate a JSON manifest file."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    fid = manifest_hash(raw)
    return Manifest(
        name=raw["name"],
        size=int(raw["size"]),
        chunk_size=int(raw["chunk_size"]),
        num_chunks=int(raw["num_chunks"]),
        chunk_hashes=list(raw["chunk_hashes"]),
        file_id=fid,
    )
