"""Out-of-band JSONL telemetry writer shared by all swarm processes."""

from __future__ import annotations

import json
from pathlib import Path
import threading
import time
from typing import Any


class TelemetryWriter:
    """Appends flushed JSONL records to a per-node telemetry file."""

    def __init__(self, path: Path | None, node: str) -> None:
        self.path = path
        self.node = node
        self._lock = threading.Lock()
        self._fp = None
        if self.path is not None:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self._fp = self.path.open("a", encoding="utf-8")

    def emit(self, kind: str, **fields: Any) -> None:
        if self._fp is None:
            return
        record = {"t": time.time(), "node": self.node, "kind": kind, **fields}
        line = json.dumps(record, separators=(",", ":")) + "\n"
        with self._lock:
            if self._fp is not None:
                self._fp.write(line)
                self._fp.flush()

    def close(self) -> None:
        with self._lock:
            if self._fp is not None:
                self._fp.flush()
                self._fp.close()
                self._fp = None
