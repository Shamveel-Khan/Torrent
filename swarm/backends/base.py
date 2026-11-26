"""Abstract interface for network backends (emulation and mininet)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any


class Backend(ABC):
    name: str = "base"

    @abstractmethod
    def build(self, n_leechers: int, mode: str) -> None:
        """Prepare the network topology or runtime environment."""

    @abstractmethod
    def teardown(self) -> None:
        """Clean up processes, virtual interfaces, or temporary state."""

    @abstractmethod
    def apply_condition(self, rtt_ms: float, loss_pct: float) -> None:
        """Apply RTT and loss parameters to the transit link / shaping layer."""

    @abstractmethod
    def start_node(
        self,
        name: str,
        argv: list[str],
        log_path: Path | None = None,
    ) -> Any:
        """Launch a process on the named logical host."""

    @abstractmethod
    def kill_node(self, name: str) -> bool:
        """Forcibly terminate a running logical node."""

    @abstractmethod
    def wait_all(self, timeout_s: float) -> None:
        """Optional backend-specific wait hook."""

    def show_routes(self) -> dict[str, str]:
        return {}

    def traceroute(self, src: str, dst: str) -> str:
        return "Traceroute is only available on the Mininet backend."
