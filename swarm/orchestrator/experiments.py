"""Resumable experiment matrix runner."""

from __future__ import annotations

import csv
import threading
from pathlib import Path
from typing import Any, Callable

from swarm.common.config import REPO_ROOT, AppConfig
from swarm.orchestrator.runner import run_single


def _already_done(run_id: str) -> bool:
    csv_path = REPO_ROOT / "results" / "runs.csv"
    if not csv_path.exists():
        return False
    with csv_path.open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            if row.get("run_id") == run_id:
                return True
    return False


def run_experiment_matrix(
    cfg: AppConfig,
    *,
    backend_name: str = "emulation",
    quick: bool = False,
    condition_names: list[str] | None = None,
    n_values: list[int] | None = None,
    reps: int | None = None,
    modes: list[str] | None = None,
    stop_event: threading.Event | None = None,
    on_progress: Callable[[int, int, str], None] | None = None,
    on_handle: Callable[[Any], None] | None = None,
) -> None:
    """Run the full experiment matrix, skipping already-completed run_ids (resumable)."""
    cond_names = condition_names or [c.name for c in cfg.experiment.conditions]
    all_n = n_values or cfg.experiment.n_values
    all_reps = reps or cfg.experiment.reps
    all_modes = modes or ["cs", "p2p"]

    tasks = [
        (m, n, c, r)
        for m in all_modes
        for n in all_n
        for c in cond_names
        for r in range(1, all_reps + 1)
    ]
    total = len(tasks)
    done = 0

    for m, n, cond, rep in tasks:
        if stop_event and stop_event.is_set():
            break
        run_id = f"{backend_name}_{m}_n{n}_{cond}_r{rep}"
        if _already_done(run_id):
            done += 1
            if on_progress:
                on_progress(done, total, run_id)
            continue

        if on_progress:
            on_progress(done, total, run_id)

        try:
            run_single(
                cfg,
                mode=m,
                n=n,
                cond_name=cond,
                rep=rep,
                quick=quick,
                backend_name=backend_name,
                run_id_override=run_id,
                on_handle=on_handle,
            )
        except Exception as exc:
            print(f"[experiments] Run {run_id} failed: {exc}")
        done += 1
        if on_progress:
            on_progress(done, total, run_id)
