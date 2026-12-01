"""CLI entry point for python -m swarm <command>."""

from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path
import sys
import urllib.request

from swarm.backends.mininet_backend import MininetBackend, check_mininet_prereqs
from swarm.baseline.client import run_baseline_client
from swarm.baseline.server import run_baseline_server
from swarm.common.config import REPO_ROOT, load_config
from swarm.common.manifest import load_manifest, make_file_and_manifest
from swarm.dashboard.app import run_dashboard
from swarm.orchestrator.runner import run_single
from swarm.peer.node import PeerNode
from swarm.tracker.app import run_tracker
from swarm.ui.app import run_ui


VENDOR_DIR = REPO_ROOT / "swarm" / "dashboard" / "static" / "vendor"
VENDOR_ASSETS = {
    "d3.v7.min.js": "https://cdn.jsdelivr.net/npm/d3@7.9.0/dist/d3.min.js",
    "plotly-basic.min.js": "https://cdn.plot.ly/plotly-basic-2.35.2.min.js",
}


def cmd_setup_vendor(_args: argparse.Namespace) -> int:
    """Download vendored JS libraries for offline dashboard use."""
    VENDOR_DIR.mkdir(parents=True, exist_ok=True)
    for filename, url in VENDOR_ASSETS.items():
        dest = VENDOR_DIR / filename
        print(f"Downloading {filename} from {url} ...")
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "p2pswarm-setup/1.0"})
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = resp.read()
            dest.write_bytes(data)
            print(f"  Saved {dest} ({len(data)} bytes)")
        except Exception as exc:
            print(f"ERROR: Failed to download {url}: {exc}", file=sys.stderr)
            return 1
    return 0


def cmd_make_file(args: argparse.Namespace) -> int:
    cfg = args.config_obj
    out_dir = REPO_ROOT / "data"
    bin_path, manifest_path, manifest = make_file_and_manifest(
        size_mb=args.size_mb,
        chunk_size=cfg.file.chunk_size,
        seed_value=cfg.file.seed_value,
        out_dir=out_dir,
    )
    print(f"Generated {bin_path} ({manifest.size} bytes, {manifest.num_chunks} chunks)")
    print(f"Manifest:  {manifest_path}")
    print(f"file_id:   {manifest.file_id}")
    return 0


def cmd_tracker(args: argparse.Namespace) -> int:
    return run_tracker(args.config_obj, host=args.host, port=args.port, telemetry_path=args.telemetry)


def cmd_peer(args: argparse.Namespace) -> int:
    cfg = args.config_obj
    manifest = load_manifest(args.manifest)
    file_path = args.file
    if file_path is None:
        if args.role == "seed":
            file_path = args.manifest.parent / manifest.name
        else:
            file_path = REPO_ROOT / "runs" / "manual" / "peers" / args.peer_id / "file.bin"
    emulate = json.loads(args.emulate) if args.emulate else None
    node = PeerNode(
        cfg=cfg,
        role=args.role,
        manifest=manifest,
        tracker_url=args.tracker,
        bind_host=args.bind,
        port=args.port,
        peer_id=args.peer_id,
        group=args.group,
        file_path=file_path,
        advertised_ip=args.ip,
        start_at=args.start_at,
        emulate_params=emulate,
        corrupt_prob=args.corrupt_prob,
        telemetry_path=args.telemetry,
        control_path=args.control,
    )
    try:
        asyncio.run(node.run())
    except KeyboardInterrupt:
        pass
    return 0


def cmd_baseline_server(args: argparse.Namespace) -> int:
    emulate = json.loads(args.emulate) if args.emulate else None
    return run_baseline_server(
        file_path=args.file,
        bind_host=args.bind,
        port=args.port,
        emulate_params=emulate,
        telemetry_path=args.telemetry,
    )


def cmd_baseline_client(args: argparse.Namespace) -> int:
    manifest = load_manifest(args.manifest)
    emulate = json.loads(args.emulate) if args.emulate else None
    return run_baseline_client(
        url=args.url,
        manifest=manifest,
        peer_id=args.peer_id,
        group=args.group,
        out_path=args.out,
        start_at=args.start_at,
        emulate_params=emulate,
        telemetry_path=args.telemetry,
    )


def cmd_mn_topo_check(args: argparse.Namespace) -> int:
    ok, msg = check_mininet_prereqs()
    if not ok:
        print(f"ERROR: {msg}", file=sys.stderr)
        return 1
    backend = MininetBackend(args.config_obj)
    try:
        backend.build(n_leechers=4, mode="p2p")
        routes = backend.show_routes()
        print("=== R1 routes ===")
        print(routes.get("r1", ""))
        print("=== R2 routes ===")
        print(routes.get("r2", ""))
        print("=== Traceroute seed -> l9 ===")
        print(backend.traceroute("seed", "l9"))
    finally:
        backend.teardown()
    return 0


def cmd_mn_calibrate(args: argparse.Namespace) -> int:
    ok, msg = check_mininet_prereqs()
    if not ok:
        print(f"ERROR: {msg}", file=sys.stderr)
        return 1
    cfg = args.config_obj
    cond = next((c for c in cfg.experiment.conditions if c.name == args.cond), None)
    if cond is None:
        print(f"ERROR: Unknown condition '{args.cond}'", file=sys.stderr)
        return 1
    backend = MininetBackend(cfg)
    try:
        backend.build(n_leechers=2, mode="p2p")
        print(backend.calibrate(rtt_ms=cond.rtt_ms, loss_pct=cond.loss_pct))
    finally:
        backend.teardown()
    return 0


def cmd_dashboard(args: argparse.Namespace) -> int:
    return run_dashboard(
        args.config_obj,
        backend_name=args.backend,
        port=args.port,
        open_browser=not args.no_browser,
    )


def cmd_ui(args: argparse.Namespace) -> int:
    return run_ui(
        args.config_obj,
        host=args.host,
        port=args.port,
        tracker_port=args.tracker_port,
        open_browser=not args.no_browser,
    )


def cmd_run(args: argparse.Namespace) -> int:
    try:
        summary = run_single(
            args.config_obj,
            mode=args.mode,
            n=args.n,
            cond_name=args.cond,
            rep=args.rep,
            quick=args.quick,
            backend_name=args.backend,
            corrupt_prob=args.corrupt_prob,
        )
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(summary, indent=2))
    return 0


def _not_implemented(name: str):
    def _handler(_args: argparse.Namespace) -> int:
        print(f"Command '{name}' is not implemented yet (upcoming phase).", file=sys.stderr)
        return 1
    return _handler


def cmd_experiments(args: argparse.Namespace) -> int:
    from swarm.orchestrator.experiments import run_experiment_matrix
    cond_list = [c.strip() for c in args.conditions.split(",")] if args.conditions else None
    try:
        run_experiment_matrix(
            args.config_obj,
            backend_name=args.backend,
            quick=args.quick,
            condition_names=cond_list,
            reps=args.reps,
        )
    except KeyboardInterrupt:
        pass
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    from swarm.orchestrator.analysis import run_report
    return run_report(args.config_obj)


def cmd_mn_capture_evidence(args: argparse.Namespace) -> int:
    import sys as _sys
    if not _sys.platform.startswith("linux"):
        print("ERROR: capture-evidence requires Linux with Mininet.", file=sys.stderr)
        return 1
    ok, msg = check_mininet_prereqs()
    if not ok:
        print(f"ERROR: {msg}", file=sys.stderr)
        return 1
    import shutil
    if not shutil.which("dumpcap"):
        print("ERROR: dumpcap not found. Install wireshark-cli.", file=sys.stderr)
        return 1
    cfg = args.config_obj
    cap_dir = REPO_ROOT / "results" / "captures"
    cap_dir.mkdir(parents=True, exist_ok=True)
    backend = MininetBackend(cfg)
    import time as _time
    try:
        backend.build(n_leechers=2, mode="p2p")
        backend.apply_condition(20.0, 0.0)
        # Start captures
        backend.start_capture("tracker", "tcp port 5000", cap_dir / "tracker_announce.pcapng")
        backend.start_capture("seed", "tcp port 6881", cap_dir / "peer_handshake_bitfield.pcapng")
        backend.start_capture("r1", "tcp port 6881", cap_dir / "transit_link.pcapng")
        # Run a quick 2-leecher transfer
        summary = run_single(cfg, mode="p2p", n=2, cond_name="base", quick=True, backend_name="mininet")
        print(json.dumps(summary, indent=2))
    finally:
        backend.stop_capture()
        backend.teardown()
    from swarm.backends.mininet_backend import restore_sudo_ownership
    restore_sudo_ownership([cap_dir])
    print(f"Captures written to {cap_dir}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m swarm",
        description="BitTorrent-Style P2P Swarm & Live Dashboard",
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=None,
        help="Path to config.toml (defaults to repo root config.toml)",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # setup-vendor
    p_vendor = sub.add_parser("setup-vendor", help="Download D3 and Plotly into static/vendor/")
    p_vendor.set_defaults(func=cmd_setup_vendor)

    # make-file
    p_make = sub.add_parser("make-file", help="Generate deterministic test file and manifest")
    p_make.add_argument("--size-mb", type=int, default=50, help="File size in MiB")
    p_make.set_defaults(func=cmd_make_file)

    # tracker
    p_tracker = sub.add_parser("tracker", help="Run the HTTP tracker")
    p_tracker.add_argument("--host", default=None)
    p_tracker.add_argument("--port", type=int, default=None)
    p_tracker.add_argument("--telemetry", type=Path, default=None)
    p_tracker.set_defaults(func=cmd_tracker)

    # peer
    p_peer = sub.add_parser("peer", help="Run a P2P peer (seed or leecher)")
    p_peer.add_argument("--role", choices=["seed", "leecher"], required=True)
    p_peer.add_argument("--manifest", type=Path, required=True)
    p_peer.add_argument("--tracker", required=True)
    p_peer.add_argument("--port", type=int, default=6881)
    p_peer.add_argument("--id", required=True, dest="peer_id")
    p_peer.add_argument("--group", choices=["A", "B", "C"], required=True)
    p_peer.add_argument("--bind", default="0.0.0.0")
    p_peer.add_argument("--ip", default=None, help="Advertised IP for tracker")
    p_peer.add_argument("--file", type=Path, default=None, help="Source file (seed) or target file (leecher)")
    p_peer.add_argument("--start-at", type=float, default=0.0)
    p_peer.add_argument("--emulate", default=None, help="JSON shaping params for emulation backend")
    p_peer.add_argument("--corrupt-prob", type=float, default=0.0)
    p_peer.add_argument("--telemetry", type=Path, default=None)
    p_peer.add_argument("--control", type=Path, default=None)
    p_peer.set_defaults(func=cmd_peer)

    # baseline-server
    p_bserv = sub.add_parser("baseline-server", help="Run HTTP/1.1 baseline file server")
    p_bserv.add_argument("--file", type=Path, required=True)
    p_bserv.add_argument("--bind", default="0.0.0.0")
    p_bserv.add_argument("--port", type=int, default=6881)
    p_bserv.add_argument("--emulate", default=None)
    p_bserv.add_argument("--telemetry", type=Path, default=None)
    p_bserv.set_defaults(func=cmd_baseline_server)

    # baseline-client
    p_bcli = sub.add_parser("baseline-client", help="Run HTTP/1.1 baseline client")
    p_bcli.add_argument("--url", required=True)
    p_bcli.add_argument("--manifest", type=Path, required=True)
    p_bcli.add_argument("--id", required=True, dest="peer_id")
    p_bcli.add_argument("--group", choices=["A", "B", "C"], required=True)
    p_bcli.add_argument("--out", type=Path, required=True)
    p_bcli.add_argument("--start-at", type=float, default=0.0)
    p_bcli.add_argument("--emulate", default=None)
    p_bcli.add_argument("--telemetry", type=Path, default=None)
    p_bcli.set_defaults(func=cmd_baseline_client)

    # dashboard
    p_dash = sub.add_parser("dashboard", help="Start the live web dashboard")
    p_dash.add_argument("--backend", choices=["emulation", "mininet"], default="emulation")
    p_dash.add_argument("--port", type=int, default=8080)
    p_dash.add_argument("--no-browser", action="store_true")
    p_dash.set_defaults(func=cmd_dashboard)

    # ui (Swarm Lab interactive panel)
    p_ui = sub.add_parser("ui", help="Start the interactive Swarm Lab control panel")
    p_ui.add_argument("--host", default="0.0.0.0", help="Host/interface to bind UI & tracker (default: 0.0.0.0)")
    p_ui.add_argument("--port", type=int, default=8080, help="Port to serve the UI (default: 8080)")
    p_ui.add_argument("--tracker-port", type=int, default=5000, help="Port for background tracker (default: 5000)")
    p_ui.add_argument("--no-browser", action="store_true", help="Do not open browser automatically")
    p_ui.set_defaults(func=cmd_ui)

    # run
    p_run = sub.add_parser("run", help="Run a single headless experiment")
    p_run.add_argument("--mode", choices=["p2p", "cs"], required=True)
    p_run.add_argument("--n", type=int, required=True)
    p_run.add_argument("--cond", default="base")
    p_run.add_argument("--rep", type=int, default=1)
    p_run.add_argument("--quick", action="store_true")
    p_run.add_argument("--backend", choices=["emulation", "mininet"], default="emulation")
    p_run.add_argument("--corrupt-prob", type=float, default=0.0)
    p_run.set_defaults(func=cmd_run)

    # experiments
    p_exp = sub.add_parser("experiments", help="Run the full resumable experiment matrix")
    p_exp.add_argument("--quick", action="store_true")
    p_exp.add_argument("--conditions", default=None, help="Comma-separated condition names")
    p_exp.add_argument("--reps", type=int, default=None)
    p_exp.add_argument("--backend", choices=["emulation", "mininet"], default="emulation")
    p_exp.set_defaults(func=cmd_experiments)

    # report
    p_rep = sub.add_parser("report", help="Aggregate runs.csv and generate matplotlib figures")
    p_rep.set_defaults(func=cmd_report)

    # mn (Mininet utilities)
    p_mn = sub.add_parser("mn", help="Mininet topology, calibration, and capture commands")
    mn_sub = p_mn.add_subparsers(dest="mn_command", required=True)
    p_mn_topo = mn_sub.add_parser("topo-check", help="Print R1/R2 routes and cross-topology traceroute")
    p_mn_topo.set_defaults(func=cmd_mn_topo_check)

    p_mn_cal = mn_sub.add_parser("calibrate", help="Run iperf3 and ping sanity checks")
    p_mn_cal.add_argument("--cond", default="base")
    p_mn_cal.set_defaults(func=cmd_mn_calibrate)

    p_mn_cap = mn_sub.add_parser("capture-evidence", help="Record .pcapng evidence traces")
    p_mn_cap.set_defaults(func=cmd_mn_capture_evidence)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        args.config_obj = load_config(args.config)
    except FileNotFoundError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
