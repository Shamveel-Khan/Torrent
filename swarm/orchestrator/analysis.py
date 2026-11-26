"""Analysis: aggregate runs.csv -> summary.csv + 7 matplotlib figures."""

from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from swarm.common.config import REPO_ROOT, AppConfig
from swarm.common.theory import d_cs, d_p2p

FIGURES_DIR = REPO_ROOT / "results" / "figures"
RUNS_CSV = REPO_ROOT / "results" / "runs.csv"
SUMMARY_CSV = REPO_ROOT / "results" / "summary.csv"

CYAN = "#22d3ee"
AMBER = "#f59e0b"
VIOLET = "#a78bfa"
GREEN = "#34d399"
RED = "#f87171"


def _fig_style():
    plt.style.use("dark_background")
    plt.rcParams.update({
        "figure.facecolor": "#080c14",
        "axes.facecolor": "#0f1624",
        "axes.edgecolor": "#334155",
        "grid.color": "#1e293b",
        "text.color": "#e2e8f0",
        "xtick.color": "#94a3b8",
        "ytick.color": "#94a3b8",
        "axes.titlesize": 12,
        "axes.labelsize": 10,
        "font.family": "sans-serif",
    })


def run_report(cfg: AppConfig) -> int:
    if not RUNS_CSV.exists():
        print("ERROR: results/runs.csv not found. Run some experiments first.")
        return 1

    df = pd.read_csv(RUNS_CSV, encoding="utf-8")
    if df.empty:
        print("ERROR: runs.csv is empty.")
        return 1

    FIGURES_DIR.mkdir(parents=True, exist_ok=True)

    # Build summary
    summary = (
        df.groupby(["backend", "mode", "n", "cond", "file_mb"])
        .agg(
            mean_dist_time=("dist_time_s", "mean"),
            std_dist_time=("dist_time_s", "std"),
            mean_peer_time=("mean_peer_time_s", "mean"),
            std_peer_time=("mean_peer_time_s", "std"),
            mean_throughput=("mean_peer_throughput_mbps", "mean"),
            mean_seed_share=("seed_share", "mean"),
            sum_hash_fail=("hash_fail", "sum"),
            sum_rerequests=("rerequests", "sum"),
            count=("dist_time_s", "count"),
        )
        .reset_index()
    )
    summary.to_csv(SUMMARY_CSV, index=False, encoding="utf-8")
    print(f"Written: {SUMMARY_CSV}")

    _fig_style()
    _gen_all_figures(df, summary, cfg)

    # Measured vs theory ratios
    print("\n=== Measured vs Theory ===")
    for _, row in summary.sort_values(["mode", "n"]).iterrows():
        f_mbit = float(row["file_mb"]) * 8.0
        if row["mode"] == "cs":
            theo = d_cs(int(row["n"]), f_mbit, cfg.rates.seed_upload)
        else:
            theo = d_p2p(int(row["n"]), f_mbit, cfg.rates.seed_upload, cfg.rates.peer_upload)
        ratio = row["mean_dist_time"] / theo if theo > 0 else float("inf")
        print(f"  {row['mode'].upper()} N={row['n']} cond={row['cond']} backend={row['backend']}: "
              f"measured={row['mean_dist_time']:.1f}s  theory={theo:.1f}s  ratio={ratio:.2f}")
    return 0


def _savefig(name: str) -> None:
    p_png = FIGURES_DIR / f"{name}.png"
    p_pdf = FIGURES_DIR / f"{name}.pdf"
    plt.tight_layout()
    plt.savefig(p_png, dpi=200, bbox_inches="tight")
    plt.savefig(p_pdf, bbox_inches="tight")
    print(f"  Saved {p_png.name}")
    plt.close()


def _gen_all_figures(df: pd.DataFrame, summary: pd.DataFrame, cfg: AppConfig) -> None:
    conds = df["cond"].unique().tolist()
    n_vals = sorted(df["n"].unique().tolist())

    # 1. Distribution time vs N per condition
    for cond in conds:
        fig, ax = plt.subplots(figsize=(7, 4.5))
        s = summary[summary["cond"] == cond]
        for mode, color, lbl in [("p2p", CYAN, "P2P"), ("cs", AMBER, "Client-Server")]:
            m = s[s["mode"] == mode].sort_values("n")
            if m.empty:
                continue
            ax.errorbar(m["n"], m["mean_dist_time"], yerr=m["std_dist_time"].fillna(0),
                        fmt=f"o-", color=color, label=lbl, capsize=4)
        # Theory lines
        file_mb = df["file_mb"].mode()[0] if not df.empty else cfg.file.default_size_mb
        f_mbit = float(file_mb) * 8.0
        if n_vals:
            ns = np.array(n_vals)
            ax.plot(ns, [d_p2p(n, f_mbit, cfg.rates.seed_upload, cfg.rates.peer_upload) for n in ns],
                    "--", color=CYAN, alpha=0.5, label="P2P theory")
            ax.plot(ns, [d_cs(n, f_mbit, cfg.rates.seed_upload) for n in ns],
                    "--", color=AMBER, alpha=0.5, label="CS theory")
        ax.set_title(f"Distribution Time vs N ({cond})")
        ax.set_xlabel("Peers (N)")
        ax.set_ylabel("Time (s)")
        ax.legend()
        ax.grid(True)
        _savefig(f"fig_time_vs_n_{cond}")

    # 2. RTT effect
    rtt_df = df[(df["mode"] == "p2p") & (df["loss_pct"] == 0)]
    if not rtt_df.empty:
        fig, ax = plt.subplots(figsize=(7, 4.5))
        for n in sorted(rtt_df["n"].unique()):
            sub = rtt_df[rtt_df["n"] == n].sort_values("rtt_ms")
            ax.plot(sub["rtt_ms"], sub["dist_time_s"], "o-", label=f"N={n}")
        ax.set_title("Distribution Time vs RTT (P2P)")
        ax.set_xlabel("RTT (ms)")
        ax.set_ylabel("Time (s)")
        ax.legend()
        ax.grid(True)
        _savefig("fig_rtt_effect")

    # 3. Loss effect
    loss_df = df[(df["mode"] == "p2p") & (df["rtt_ms"] <= 25)]
    if not loss_df.empty and loss_df["loss_pct"].nunique() > 1:
        fig, ax = plt.subplots(figsize=(7, 4.5))
        for n in sorted(loss_df["n"].unique()):
            sub = loss_df[loss_df["n"] == n].sort_values("loss_pct")
            ax.plot(sub["loss_pct"], sub["dist_time_s"], "o-", label=f"N={n}")
        ax.set_title("Distribution Time vs Loss % (P2P)")
        ax.set_xlabel("Loss (%)")
        ax.set_ylabel("Time (s)")
        ax.legend()
        ax.grid(True)
        _savefig("fig_loss_effect")

    # 4. Seed share vs N
    p2p_df = df[df["mode"] == "p2p"]
    if not p2p_df.empty:
        agg = p2p_df.groupby("n")["seed_share"].mean().reset_index()
        fig, ax = plt.subplots(figsize=(7, 4))
        ax.bar(agg["n"].astype(str), agg["seed_share"] * 100, color=VIOLET)
        ax.set_title("Seed Share vs N (P2P)")
        ax.set_xlabel("Peers (N)")
        ax.set_ylabel("Seed Share (%)")
        ax.grid(True, axis="y")
        _savefig("fig_seed_share")

    # 5. Per-peer throughput vs N
    if not p2p_df.empty:
        agg = p2p_df.groupby("n")["mean_peer_throughput_mbps"].mean().reset_index()
        fig, ax = plt.subplots(figsize=(7, 4))
        ax.plot(agg["n"], agg["mean_peer_throughput_mbps"], "o-", color=CYAN, label="P2P")
        ax.axhline(y=cfg.rates.peer_upload, color=RED, linestyle="--", label="Upload cap (5 Mbps)")
        ax.set_title("Mean Per-Peer Throughput vs N (P2P)")
        ax.set_xlabel("Peers (N)")
        ax.set_ylabel("Throughput (Mbps)")
        ax.legend()
        ax.grid(True)
        _savefig("fig_throughput")

    # 6. Hash failures and re-requests
    if "hash_fail" in df.columns and df["hash_fail"].sum() > 0:
        fig, ax = plt.subplots(figsize=(7, 4))
        idx = range(len(df))
        ax.bar(idx, df["hash_fail"], color=RED, label="Hash Fail")
        ax.bar(idx, df["rerequests"], bottom=df["hash_fail"], color=AMBER, label="Re-requests")
        ax.set_title("Hash Failures and Re-requests per Run")
        ax.set_xlabel("Run index")
        ax.set_ylabel("Count")
        ax.legend()
        ax.grid(True, axis="y")
        _savefig("fig_hash_faults")

    # 7. Completion timeline from latest p2p run
    latest_runs_dir = REPO_ROOT / "runs"
    p2p_runs = sorted([d for d in latest_runs_dir.iterdir()
                       if d.is_dir() and "p2p" in d.name and (d / "telemetry").exists()],
                      reverse=True)
    if p2p_runs:
        import json
        tdir = p2p_runs[0] / "telemetry"
        meta_p = p2p_runs[0] / "run.json"
        t0 = json.loads(meta_p.read_text(encoding="utf-8")).get("t0", 0) if meta_p.exists() else 0
        completions = []
        for jp in sorted(tdir.glob("l*.jsonl")):
            for line in jp.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                try:
                    r = json.loads(line)
                    if r.get("kind") == "event" and r.get("name") == "completed":
                        completions.append(float(r.get("completed_at") or r["t"]) - t0)
                except Exception:
                    pass
        if completions:
            completions.sort()
            fig, ax = plt.subplots(figsize=(7, 4))
            ax.step(completions, range(1, len(completions) + 1), where="post", color=GREEN)
            ax.set_title(f"Peer Completion Timeline ({p2p_runs[0].name})")
            ax.set_xlabel("Time (s from t0)")
            ax.set_ylabel("Completed Peers")
            ax.grid(True)
            _savefig("fig_completion_timeline")
