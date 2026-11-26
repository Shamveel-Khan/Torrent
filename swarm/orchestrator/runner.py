"""Single-run orchestrator for both emulation and mininet backends."""

from __future__ import annotations

import csv
import json
from pathlib import Path
import sys
import time
from typing import Any

from swarm.backends.base import Backend
from swarm.backends.emulation import EmulationBackend
from swarm.backends.mininet_backend import (
    MininetBackend,
    host_ip_for,
    restore_sudo_ownership,
    select_leechers,
)
from swarm.common.config import REPO_ROOT, AppConfig, ConditionConfig
from swarm.common.manifest import Manifest, load_manifest, make_file_and_manifest
from swarm.common.theory import d_cs, d_p2p


RUNS_CSV_COLUMNS = [
    "run_id",
    "backend",
    "mode",
    "n",
    "cond",
    "rtt_ms",
    "loss_pct",
    "rep",
    "file_mb",
    "dist_time_s",
    "mean_peer_time_s",
    "mean_peer_throughput_mbps",
    "seed_up_bytes",
    "total_up_bytes",
    "seed_share",
    "hash_fail",
    "rerequests",
    "killed_peers",
    "started_at",
]


def ensure_file_and_manifest(cfg: AppConfig, file_mb: int) -> tuple[Path, Path, Manifest]:
    data_dir = REPO_ROOT / "data"
    bin_path = data_dir / f"file_{file_mb}mb.bin"
    manifest_path = data_dir / f"file_{file_mb}mb.manifest.json"
    if bin_path.exists() and manifest_path.exists():
        return bin_path, manifest_path, load_manifest(manifest_path)
    return make_file_and_manifest(
        size_mb=file_mb,
        chunk_size=cfg.file.chunk_size,
        seed_value=cfg.file.seed_value,
        out_dir=data_dir,
    )


def get_condition(cfg: AppConfig, cond_name: str) -> ConditionConfig:
    for c in cfg.experiment.conditions:
        if c.name == cond_name:
            return c
    raise ValueError(f"Unknown condition '{cond_name}'. Available: {[c.name for c in cfg.experiment.conditions]}")


def make_backend(cfg: AppConfig, name: str) -> Backend:
    if name == "emulation":
        return EmulationBackend(cfg)
    if name == "mininet":
        return MininetBackend(cfg)
    raise ValueError(f"Unknown backend: {name}")


def _read_final_records(telem_dir: Path, leechers: list[str]) -> dict[str, dict]:
    finals: dict[str, dict] = {}
    for lname in leechers:
        p = telem_dir / f"{lname}.jsonl"
        if not p.exists():
            continue
        try:
            for line in p.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                rec = json.loads(line)
                if rec.get("kind") == "final":
                    finals[lname] = rec
        except Exception:
            pass
    return finals


def _leechers_completed(telem_dir: Path, leechers: list[str], killed: set[str]) -> dict[str, float]:
    """Return {leecher: completed_at} from 'completed' events or 'final' records."""
    done: dict[str, float] = {}
    for lname in leechers:
        if lname in killed:
            continue
        p = telem_dir / f"{lname}.jsonl"
        if not p.exists():
            continue
        try:
            for line in p.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                rec = json.loads(line)
                if rec.get("kind") == "event" and rec.get("name") == "completed":
                    done[lname] = float(rec.get("completed_at") or rec["t"])
                elif rec.get("kind") == "final" and rec.get("completed_at"):
                    done[lname] = float(rec["completed_at"])
        except Exception:
            pass
    return done


class ActiveRunHandle:
    """Holds live state for a running experiment so the dashboard can control it."""

    def __init__(self, run_id: str, run_dir: Path, backend: Backend, cfg: AppConfig) -> None:
        self.run_id = run_id
        self.run_dir = run_dir
        self.backend = backend
        self.cfg = cfg
        self.control_path = run_dir / "control.json"
        self.killed_peers: list[str] = []
        self.stop_requested = False
        self.rtt_ms = 20.0
        self.loss_pct = 0.0
        self.corrupt_prob = 0.0

    def write_control(self) -> None:
        data = {
            "rtt_ms": self.rtt_ms,
            "loss_pct": self.loss_pct,
            "corrupt_prob": self.corrupt_prob,
        }
        self.control_path.write_text(json.dumps(data), encoding="utf-8")

    def kill_peer(self, peer_id: str) -> bool:
        ok = self.backend.kill_node(peer_id)
        if ok and peer_id not in self.killed_peers:
            self.killed_peers.append(peer_id)
            telem_p = self.run_dir / "telemetry" / f"{peer_id}.jsonl"
            with telem_p.open("a", encoding="utf-8") as f:
                f.write(json.dumps({"t": time.time(), "node": peer_id, "kind": "event", "name": "killed"}) + "\n")
                f.flush()
        return ok

    def update_condition(self, rtt_ms: float, loss_pct: float) -> None:
        self.rtt_ms = rtt_ms
        self.loss_pct = loss_pct
        self.backend.apply_condition(rtt_ms, loss_pct)
        self.write_control()

    def update_corrupt(self, corrupt_prob: float) -> None:
        self.corrupt_prob = corrupt_prob
        self.write_control()

    def request_stop(self) -> None:
        self.stop_requested = True


def run_single(
    cfg: AppConfig,
    *,
    mode: str,
    n: int,
    cond_name: str = "base",
    rep: int = 1,
    quick: bool = False,
    backend_name: str = "emulation",
    corrupt_prob: float = 0.0,
    rtt_override: float | None = None,
    loss_override: float | None = None,
    file_mb_override: int | None = None,
    run_id_override: str | None = None,
    on_handle: Any = None,
) -> dict:
    """Execute one complete P2P or CS run and append summary to results/runs.csv."""
    if file_mb_override is not None:
        file_mb = file_mb_override
    else:
        file_mb = cfg.experiment.quick_file_mb if quick else cfg.file.default_size_mb

    cond = get_condition(cfg, cond_name)
    rtt_ms = cond.rtt_ms if rtt_override is None else rtt_override
    loss_pct = cond.loss_pct if loss_override is None else loss_override

    run_id = run_id_override or f"{backend_name}_{mode}_n{n}_{cond_name}_r{rep}"
    run_dir = REPO_ROOT / "runs" / run_id
    telem_dir = run_dir / "telemetry"
    logs_dir = run_dir / "logs"
    peers_dir = run_dir / "peers"
    for d in (telem_dir, logs_dir, peers_dir):
        d.mkdir(parents=True, exist_ok=True)

    bin_path, manifest_path, manifest = ensure_file_and_manifest(cfg, file_mb)
    leechers = select_leechers(n)

    file_mbit = (manifest.size * 8.0) / 1_000_000.0
    theo_s = d_cs(n, file_mbit, cfg.rates.seed_upload) if mode == "cs" else d_p2p(
        n, file_mbit, cfg.rates.seed_upload, cfg.rates.peer_upload
    )
    timeout_s = max(60.0, theo_s * 10.0)

    backend = make_backend(cfg, backend_name)
    handle = ActiveRunHandle(run_id, run_dir, backend, cfg)
    handle.rtt_ms = rtt_ms
    handle.loss_pct = loss_pct
    handle.corrupt_prob = corrupt_prob
    handle.write_control()

    start_delay = 5.0 if backend_name == "mininet" else 3.0
    t0 = time.time() + start_delay

    run_meta = {
        "run_id": run_id,
        "backend": backend_name,
        "mode": mode,
        "n": n,
        "cond": cond_name,
        "rtt_ms": rtt_ms,
        "loss_pct": loss_pct,
        "rep": rep,
        "file_mb": file_mb,
        "num_chunks": manifest.num_chunks,
        "t0": t0,
        "started_at": time.time(),
        "leechers": leechers,
    }
    (run_dir / "run.json").write_text(json.dumps(run_meta, indent=2), encoding="utf-8")

    if on_handle is not None:
        on_handle(handle)

    try:
        backend.build(n_leechers=n, mode=mode)
        backend.apply_condition(rtt_ms, loss_pct)

        if backend_name == "mininet":
            tracker_ip = host_ip_for("tracker")
            seed_ip = host_ip_for("seed")
        else:
            tracker_ip = "127.0.0.1"
            seed_ip = "127.0.0.1"

        tracker_url = f"http://{tracker_ip}:{cfg.tracker.port}"

        if mode == "p2p":
            backend.start_node(
                "tracker",
                [
                    sys.executable, "-m", "swarm", "tracker",
                    "--host", "0.0.0.0" if backend_name == "mininet" else "127.0.0.1",
                    "--port", str(cfg.tracker.port),
                    "--telemetry", str(telem_dir / "tracker.jsonl"),
                ],
                log_path=logs_dir / "tracker.log",
            )
            time.sleep(0.8)

            seed_emu = json.dumps({"rate_mbps": cfg.rates.seed_upload, "rtt_ms": rtt_ms, "loss_pct": loss_pct})
            seed_argv = [
                sys.executable, "-m", "swarm", "peer",
                "--role", "seed",
                "--manifest", str(manifest_path),
                "--tracker", tracker_url,
                "--bind", seed_ip,
                "--ip", seed_ip,
                "--port", str(cfg.peer.listen_port),
                "--id", "seed",
                "--group", "A",
                "--file", str(bin_path),
                "--corrupt-prob", str(corrupt_prob),
                "--telemetry", str(telem_dir / "seed.jsonl"),
                "--control", str(handle.control_path),
            ]
            if backend_name == "emulation":
                seed_argv.extend(["--emulate", seed_emu])
            backend.start_node("seed", seed_argv, log_path=logs_dir / "seed.log")

            for idx, lname in enumerate(leechers):
                num = int(lname[1:])
                grp = "B" if num <= 8 else "C"
                lip = host_ip_for(lname) if backend_name == "mininet" else "127.0.0.1"
                lport = cfg.peer.listen_port if backend_name == "mininet" else (cfg.peer.listen_port + 1 + idx)
                leech_emu = json.dumps({"rate_mbps": cfg.rates.peer_upload, "rtt_ms": rtt_ms, "loss_pct": loss_pct})
                l_argv = [
                    sys.executable, "-m", "swarm", "peer",
                    "--role", "leecher",
                    "--manifest", str(manifest_path),
                    "--tracker", tracker_url,
                    "--bind", lip,
                    "--ip", lip,
                    "--port", str(lport),
                    "--id", lname,
                    "--group", grp,
                    "--file", str(peers_dir / lname / "file.bin"),
                    "--start-at", str(t0),
                    "--corrupt-prob", str(corrupt_prob),
                    "--telemetry", str(telem_dir / f"{lname}.jsonl"),
                    "--control", str(handle.control_path),
                ]
                if backend_name == "emulation":
                    l_argv.extend(["--emulate", leech_emu])
                backend.start_node(lname, l_argv, log_path=logs_dir / f"{lname}.log")
        else:
            # Client-server baseline
            srv_emu = json.dumps({"rate_mbps": cfg.rates.seed_upload, "rtt_ms": rtt_ms, "loss_pct": loss_pct})
            srv_argv = [
                sys.executable, "-m", "swarm", "baseline-server",
                "--file", str(bin_path),
                "--bind", seed_ip,
                "--port", str(cfg.peer.listen_port),
                "--telemetry", str(telem_dir / "seed.jsonl"),
            ]
            if backend_name == "emulation":
                srv_argv.extend(["--emulate", srv_emu])
            backend.start_node("seed", srv_argv, log_path=logs_dir / "seed.log")
            time.sleep(0.5)

            for lname in leechers:
                num = int(lname[1:])
                grp = "B" if num <= 8 else "C"
                cli_emu = json.dumps({"rate_mbps": cfg.rates.peer_upload, "rtt_ms": rtt_ms, "loss_pct": loss_pct})
                c_argv = [
                    sys.executable, "-m", "swarm", "baseline-client",
                    "--url", f"http://{seed_ip}:{cfg.peer.listen_port}/file",
                    "--manifest", str(manifest_path),
                    "--id", lname,
                    "--group", grp,
                    "--out", str(peers_dir / lname / "file.bin"),
                    "--start-at", str(t0),
                    "--telemetry", str(telem_dir / f"{lname}.jsonl"),
                ]
                if backend_name == "emulation":
                    c_argv.extend(["--emulate", cli_emu])
                backend.start_node(lname, c_argv, log_path=logs_dir / f"{lname}.log")

        # Wait for all active (non-killed) leechers to complete
        deadline = t0 + timeout_s
        completed_map: dict[str, float] = {}
        while time.time() < deadline and not handle.stop_requested:
            killed_set = set(handle.killed_peers)
            completed_map = _leechers_completed(telem_dir, leechers, killed_set)
            active_leechers = [l for l in leechers if l not in killed_set]
            if active_leechers and len(completed_map) >= len(active_leechers):
                time.sleep(0.6)
                break
            time.sleep(0.3)
    finally:
        backend.teardown()

    # Collect final stats from telemetry
    summary = _build_summary(
        run_meta=run_meta,
        telem_dir=telem_dir,
        leechers=leechers,
        killed_peers=handle.killed_peers,
        file_bytes=manifest.size,
        t0=t0,
    )
    (run_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    _append_runs_csv(summary)
    if backend_name == "mininet":
        restore_sudo_ownership([run_dir, REPO_ROOT / "results"])
    return summary


def _build_summary(
    *,
    run_meta: dict,
    telem_dir: Path,
    leechers: list[str],
    killed_peers: list[str],
    file_bytes: int,
    t0: float,
) -> dict:
    killed_set = set(killed_peers)
    completed_map = _leechers_completed(telem_dir, leechers, killed_set)
    finals = _read_final_records(telem_dir, ["seed"] + leechers)

    # Also read latest state if final wasn't flushed before SIGTERM
    latest_state: dict[str, dict] = {}
    for node in ["seed"] + leechers:
        p = telem_dir / f"{node}.jsonl"
        if not p.exists():
            continue
        for line in p.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                rec = json.loads(line)
                if rec.get("kind") == "state":
                    latest_state[node] = rec
            except Exception:
                pass

    peer_times = [max(0.01, t_done - t0) for t_done in completed_map.values()]
    dist_time_s = max(peer_times) if peer_times else 0.0
    mean_peer_time_s = (sum(peer_times) / len(peer_times)) if peer_times else 0.0
    file_mbit = (file_bytes * 8.0) / 1_000_000.0
    mean_tp = (sum(file_mbit / pt for pt in peer_times) / len(peer_times)) if peer_times else 0.0

    def _stat(node: str, key: str) -> int:
        if node in finals and key in finals[node]:
            return int(finals[node][key])
        if node in latest_state and key in latest_state[node]:
            return int(latest_state[node][key])
        return 0

    seed_up = _stat("seed", "up_bytes")
    total_up = seed_up + sum(_stat(l, "up_bytes") for l in leechers)
    seed_share = (seed_up / total_up) if total_up > 0 else 1.0
    hash_fail = sum(_stat(l, "hash_fail") for l in leechers)
    rerequests = sum(_stat(l, "rerequests") for l in leechers)

    return {
        "run_id": run_meta["run_id"],
        "backend": run_meta["backend"],
        "mode": run_meta["mode"],
        "n": run_meta["n"],
        "cond": run_meta["cond"],
        "rtt_ms": run_meta["rtt_ms"],
        "loss_pct": run_meta["loss_pct"],
        "rep": run_meta["rep"],
        "file_mb": run_meta["file_mb"],
        "dist_time_s": round(dist_time_s, 3),
        "mean_peer_time_s": round(mean_peer_time_s, 3),
        "mean_peer_throughput_mbps": round(mean_tp, 3),
        "seed_up_bytes": seed_up,
        "total_up_bytes": total_up,
        "seed_share": round(seed_share, 4),
        "hash_fail": hash_fail,
        "rerequests": rerequests,
        "killed_peers": ";".join(killed_peers),
        "started_at": round(run_meta["started_at"], 3),
    }


def _append_runs_csv(summary: dict) -> None:
    results_dir = REPO_ROOT / "results"
    results_dir.mkdir(parents=True, exist_ok=True)
    csv_path = results_dir / "runs.csv"
    write_header = not csv_path.exists()
    with csv_path.open("a", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=RUNS_CSV_COLUMNS)
        if write_header:
            writer.writeheader()
        writer.writerow({k: summary.get(k, "") for k in RUNS_CSV_COLUMNS})
