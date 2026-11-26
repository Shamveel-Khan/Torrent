"""Cross-platform child process spawn and termination using psutil."""

from __future__ import annotations

from pathlib import Path
import subprocess
import sys

import psutil


def spawn_python_module(
    module_args: list[str],
    log_path: Path | None = None,
) -> subprocess.Popen:
    """Spawn [sys.executable, '-m', 'swarm', *module_args] cross-platform."""
    cmd = [sys.executable, "-m", "swarm", *module_args]
    kwargs: dict = {}
    if sys.platform == "win32":
        kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP

    if log_path is not None:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        fp = log_path.open("w", encoding="utf-8")
        kwargs["stdout"] = fp
        kwargs["stderr"] = subprocess.STDOUT
    else:
        kwargs["stdout"] = subprocess.DEVNULL
        kwargs["stderr"] = subprocess.STDOUT

    proc = subprocess.Popen(cmd, **kwargs)
    return proc


def stop_process_tree(pid: int, grace_s: float = 3.0) -> bool:
    """Terminate a process and all its children, killing after grace_s."""
    try:
        parent = psutil.Process(pid)
    except psutil.NoSuchProcess:
        return False

    children = parent.children(recursive=True)
    for child in children:
        try:
            child.terminate()
        except psutil.NoSuchProcess:
            pass
    try:
        parent.terminate()
    except psutil.NoSuchProcess:
        return True

    procs = children + [parent]
    _, alive = psutil.wait_procs(procs, timeout=grace_s)
    for p in alive:
        try:
            p.kill()
        except psutil.NoSuchProcess:
            pass
    return True


def kill_process_now(pid: int) -> bool:
    """Immediately kill a process and its children (for mid-run fault demos)."""
    try:
        parent = psutil.Process(pid)
    except psutil.NoSuchProcess:
        return False
    for child in parent.children(recursive=True):
        try:
            child.kill()
        except psutil.NoSuchProcess:
            pass
    try:
        parent.kill()
    except psutil.NoSuchProcess:
        pass
    return True
