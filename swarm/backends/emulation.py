"""Emulation network backend (Arch Linux + Windows, loopback + app-layer shaping)."""

from __future__ import annotations

from pathlib import Path
import subprocess
import time

from swarm.backends.base import Backend
from swarm.backends.procs import kill_process_now, spawn_python_module, stop_process_tree
from swarm.common.config import AppConfig


class EmulationBackend(Backend):
    name = "emulation"

    def __init__(self, cfg: AppConfig) -> None:
        self.cfg = cfg
        self.procs: dict[str, subprocess.Popen] = {}
        self.rtt_ms = 20.0
        self.loss_pct = 0.0

    def build(self, n_leechers: int, mode: str) -> None:
        self.procs.clear()

    def apply_condition(self, rtt_ms: float, loss_pct: float) -> None:
        self.rtt_ms = rtt_ms
        self.loss_pct = loss_pct

    def start_node(
        self,
        name: str,
        argv: list[str],
        log_path: Path | None = None,
    ) -> subprocess.Popen:
        # argv starts with [sys.executable, '-m', 'swarm', ...] -> strip prefix for spawn_python_module
        if len(argv) >= 3 and argv[1] == "-m" and argv[2] == "swarm":
            mod_args = argv[3:]
        else:
            mod_args = argv
        proc = spawn_python_module(mod_args, log_path=log_path)
        self.procs[name] = proc
        return proc

    def kill_node(self, name: str) -> bool:
        proc = self.procs.get(name)
        if proc is None:
            return False
        return kill_process_now(proc.pid)

    def wait_all(self, timeout_s: float) -> None:
        deadline = time.time() + timeout_s
        for name, proc in list(self.procs.items()):
            if name.startswith("l"):
                rem = max(0.1, deadline - time.time())
                try:
                    proc.wait(timeout=rem)
                except subprocess.TimeoutExpired:
                    pass

    def teardown(self) -> None:
        for proc in list(self.procs.values()):
            if proc.poll() is None:
                stop_process_tree(proc.pid, grace_s=3.0)
        self.procs.clear()
