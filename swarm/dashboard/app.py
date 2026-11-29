"""Flask web dashboard: static SPA, REST API, SSE stream, and control plane."""

from __future__ import annotations

import csv
import json
import logging
from pathlib import Path
import queue
import random
import threading
import time
import webbrowser

from flask import Flask, Response, jsonify, request, send_from_directory

from swarm.backends.mininet_backend import check_mininet_prereqs, host_ip_for
from swarm.common.config import REPO_ROOT, AppConfig
from swarm.common.theory import d_cs, d_p2p
from swarm.dashboard.collector import TelemetryCollector
from swarm.orchestrator.runner import ActiveRunHandle, run_single


STATIC_DIR = Path(__file__).resolve().parent / "static"


class DashboardController:
    """Manages active single runs, POC demos, and experiment matrices from the UI."""

    def __init__(self, cfg: AppConfig, backend_name: str, collector: TelemetryCollector) -> None:
        self.cfg = cfg
        self.backend_name = backend_name
        self.collector = collector
        self._lock = threading.Lock()
        self.active_handle: ActiveRunHandle | None = None
        self.run_thread: threading.Thread | None = None
        self.exp_stop_flag = threading.Event()
        self.exp_status: dict = {"running": False, "done": 0, "total": 0, "current": ""}

    def is_busy(self) -> bool:
        return self.run_thread is not None and self.run_thread.is_alive()

    def start_run(self, params: dict) -> tuple[bool, str]:
        with self._lock:
            if self.is_busy():
                return False, "A run or experiment is already in progress."
            self.exp_stop_flag.clear()
            t = threading.Thread(target=self._run_worker, args=(params,), daemon=True)
            self.run_thread = t
            t.start()
            return True, "started"

    def _run_worker(self, params: dict) -> None:
        poc_demo = bool(params.get("poc_demo", False))
        mode_sel = params.get("mode", "p2p")
        modes = ["p2p", "cs"] if (mode_sel == "both" or poc_demo) else [mode_sel]
        n = int(params.get("n", 8 if poc_demo else 8))
        cond = params.get("cond", "base")
        quick = bool(params.get("quick", False))
        file_mb = params.get("file_mb")
        if file_mb is not None:
            file_mb = int(file_mb)
        rtt_ov = float(params["rtt_ms"]) if params.get("rtt_ms") is not None else None
        loss_ov = float(params["loss_pct"]) if params.get("loss_pct") is not None else None
        corrupt = float(params.get("corrupt_prob", 0.0))

        for m in modes:
            if self.exp_stop_flag.is_set():
                break
            run_id = f"{self.backend_name}_{m}_n{n}_{cond}_{int(time.time())}"
            run_dir = REPO_ROOT / "runs" / run_id

            def _on_handle(h: ActiveRunHandle) -> None:
                self.active_handle = h
                meta_p = h.run_dir / "run.json"
                meta = json.loads(meta_p.read_text(encoding="utf-8")) if meta_p.exists() else {}
                self.collector.set_active_run(h.run_id, h.run_dir, meta, status="running")
                if poc_demo and m == "p2p":
                    threading.Thread(target=self._poc_auto_kill, args=(h,), daemon=True).start()

            try:
                run_single(
                    self.cfg,
                    mode=m,
                    n=n,
                    cond_name=cond,
                    rep=1,
                    quick=quick,
                    backend_name=self.backend_name,
                    corrupt_prob=corrupt,
                    rtt_override=rtt_ov,
                    loss_override=loss_ov,
                    file_mb_override=file_mb,
                    run_id_override=run_id,
                    on_handle=_on_handle,
                )
            finally:
                self.collector.mark_finished()
                self.active_handle = None

    def _poc_auto_kill(self, handle: ActiveRunHandle) -> None:
        # Wait until ~30% average progress, then kill one leecher to demonstrate F7 resilience
        while self.active_handle is handle and not handle.stop_requested:
            time.sleep(1.0)
            snap = self.collector.state.to_snapshot()
            nodes = snap.get("nodes", {})
            leechers = [v for k, v in nodes.items() if k.startswith("l") and not v.get("killed")]
            if not leechers:
                continue
            avg_pct = sum(
                (n["have_count"] / max(n["num_chunks"], 1)) for n in leechers
            ) / len(leechers)
            if avg_pct >= 0.30:
                victim = random.choice(leechers)["node"]
                handle.kill_peer(victim)
                break

    def stop_run(self) -> bool:
        self.exp_stop_flag.set()
        if self.active_handle is not None:
            self.active_handle.request_stop()
            return True
        return False


def create_dashboard_app(cfg: AppConfig, backend_name: str = "emulation") -> Flask:
    app = Flask(__name__, static_folder=str(STATIC_DIR), static_url_path="/static")
    logging.getLogger("werkzeug").setLevel(logging.WARNING)

    collector = TelemetryCollector()
    controller = DashboardController(cfg, backend_name, collector)

    @app.get("/")
    @app.get("/live")
    @app.get("/chunks")
    @app.get("/metrics")
    @app.get("/inspector")
    @app.get("/topology")
    @app.get("/control")
    @app.get("/results")
    @app.get("/evidence")
    def index():
        return send_from_directory(STATIC_DIR, "index.html")

    @app.get("/api/config")
    def api_config():
        mn_ok, mn_msg = check_mininet_prereqs()
        return jsonify({
            "backend": backend_name,
            "mininet_available": mn_ok,
            "mininet_reason": mn_msg,
            "file": {
                "chunk_size": cfg.file.chunk_size,
                "default_size_mb": cfg.file.default_size_mb,
            },
            "rates": {
                "seed_upload": cfg.rates.seed_upload,
                "peer_upload": cfg.rates.peer_upload,
            },
            "experiment": {
                "n_values": cfg.experiment.n_values,
                "reps": cfg.experiment.reps,
                "quick_file_mb": cfg.experiment.quick_file_mb,
                "conditions": [
                    {"name": c.name, "rtt_ms": c.rtt_ms, "loss_pct": c.loss_pct}
                    for c in cfg.experiment.conditions
                ],
            },
        })

    @app.get("/api/status")
    def api_status():
        return jsonify({
            "backend": backend_name,
            "busy": controller.is_busy(),
            "experiments": controller.exp_status,
            "snapshot": collector.state.to_snapshot(),
        })

    @app.get("/api/stream")
    def api_stream():
        q = collector.subscribe()

        def gen():
            try:
                while True:
                    try:
                        ev_name, payload = q.get(timeout=10.0)
                        yield f"event: {ev_name}\ndata: {json.dumps(payload, separators=(',', ':'))}\n\n"
                    except queue.Empty:
                        yield ": keepalive\n\n"
            finally:
                collector.unsubscribe(q)

        return Response(gen(), mimetype="text/event-stream")

    @app.get("/api/runs")
    def api_runs():
        runs_dir = REPO_ROOT / "runs"
        items = []
        if runs_dir.exists():
            for d in sorted(runs_dir.iterdir(), reverse=True):
                if not d.is_dir():
                    continue
                meta_p = d / "run.json"
                sum_p = d / "summary.json"
                if not meta_p.exists():
                    continue
                try:
                    meta = json.loads(meta_p.read_text(encoding="utf-8"))
                    summary = json.loads(sum_p.read_text(encoding="utf-8")) if sum_p.exists() else None
                    items.append({"run_id": d.name, "meta": meta, "summary": summary})
                except Exception:
                    pass
        return jsonify(items)

    @app.get("/api/runs/<run_id>")
    def api_run_detail(run_id: str):
        d = REPO_ROOT / "runs" / run_id
        if not d.exists():
            return jsonify({"error": "not found"}), 404
        meta = json.loads((d / "run.json").read_text(encoding="utf-8")) if (d / "run.json").exists() else {}
        sum_p = d / "summary.json"
        summary = json.loads(sum_p.read_text(encoding="utf-8")) if sum_p.exists() else None
        return jsonify({"run_id": run_id, "meta": meta, "summary": summary})

    @app.get("/api/runs/<run_id>/telemetry")
    def api_run_telemetry(run_id: str):
        tdir = REPO_ROOT / "runs" / run_id / "telemetry"
        if not tdir.exists():
            return jsonify({"error": "not found"}), 404
        records = []
        for p in sorted(tdir.glob("*.jsonl")):
            for line in p.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    try:
                        records.append(json.loads(line))
                    except json.JSONDecodeError:
                        pass
        records.sort(key=lambda r: r.get("t", 0.0))
        return jsonify(records)

    @app.get("/api/results")
    def api_results():
        csv_path = REPO_ROOT / "results" / "runs.csv"
        rows = []
        if csv_path.exists():
            with csv_path.open("r", encoding="utf-8", newline="") as f:
                for r in csv.DictReader(f):
                    for k in ("n", "rep", "file_mb", "seed_up_bytes", "total_up_bytes", "hash_fail", "rerequests"):
                        if r.get(k) not in (None, ""):
                            r[k] = int(float(r[k]))
                    for k in ("rtt_ms", "loss_pct", "dist_time_s", "mean_peer_time_s", "mean_peer_throughput_mbps", "seed_share", "started_at"):
                        if r.get(k) not in (None, ""):
                            r[k] = float(r[k])
                    rows.append(r)

        theory = {}
        for size_mb in (cfg.experiment.quick_file_mb, cfg.file.default_size_mb):
            f_mbit = size_mb * 8.0
            theory[str(size_mb)] = {
                str(n): {
                    "cs": round(d_cs(n, f_mbit, cfg.rates.seed_upload), 2),
                    "p2p": round(d_p2p(n, f_mbit, cfg.rates.seed_upload, cfg.rates.peer_upload), 2),
                }
                for n in cfg.experiment.n_values
            }
        return jsonify({"runs": rows, "theory": theory})

    @app.get("/api/topology")
    def api_topology():
        routes = {}
        if controller.active_handle is not None and backend_name == "mininet":
            routes = controller.active_handle.backend.show_routes()
        return jsonify({
            "backend": backend_name,
            "subnets": [
                {"name": "Subnet A (Origin)", "cidr": "10.0.1.0/24", "router_ip": "10.0.1.1", "hosts": [
                    {"name": "tracker", "ip": "10.0.1.10", "port": cfg.tracker.port},
                    {"name": "seed", "ip": "10.0.1.11", "port": cfg.peer.listen_port},
                ]},
                {"name": "Subnet B (Group 1)", "cidr": "10.0.2.0/24", "router_ip": "10.0.2.1", "hosts": [
                    {"name": f"l{i}", "ip": host_ip_for(f"l{i}"), "port": cfg.peer.listen_port} for i in range(1, 9)
                ]},
                {"name": "Subnet C (Group 2)", "cidr": "10.0.3.0/24", "router_ip": "10.0.3.1", "hosts": [
                    {"name": f"l{i}", "ip": host_ip_for(f"l{i}"), "port": cfg.peer.listen_port} for i in range(9, 17)
                ]},
            ],
            "transit": {"cidr": "10.0.0.0/30", "r1": "10.0.0.1", "r2": "10.0.0.2"},
            "routes": routes,
        })

    @app.post("/api/topology/traceroute")
    def api_traceroute():
        data = request.get_json(silent=True) or {}
        src = data.get("src", "seed")
        dst = data.get("dst", "l9")
        if controller.active_handle is not None and backend_name == "mininet":
            out = controller.active_handle.backend.traceroute(src, dst)
        else:
            out = f"Mininet backend only (currently running '{backend_name}')."
        return jsonify({"output": out})

    @app.get("/api/captures")
    def api_captures():
        cap_dir = REPO_ROOT / "results" / "captures"
        files = []
        if cap_dir.exists():
            for p in sorted(cap_dir.glob("*.pcapng")):
                st = p.stat()
                files.append({"name": p.name, "size": st.st_size, "mtime": st.st_mtime})
        scr_dir = REPO_ROOT / "docs" / "screenshots"
        screenshots = []
        if scr_dir.exists():
            for p in sorted(scr_dir.iterdir()):
                if p.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}:
                    screenshots.append({"name": p.name, "size": p.stat().st_size})
        return jsonify({"captures": files, "screenshots": screenshots})

    @app.get("/captures/<path:filename>")
    def download_capture(filename: str):
        return send_from_directory(REPO_ROOT / "results" / "captures", filename, as_attachment=True)

    @app.get("/tools/p2pswarm.lua")
    def download_dissector():
        return send_from_directory(REPO_ROOT / "tools", "p2pswarm.lua", as_attachment=True)

    @app.get("/screenshots/<path:filename>")
    def serve_screenshot(filename: str):
        return send_from_directory(REPO_ROOT / "docs" / "screenshots", filename)

    @app.post("/api/run/start")
    def api_run_start():
        params = request.get_json(silent=True) or {}
        ok, msg = controller.start_run(params)
        return jsonify({"ok": ok, "message": msg}), (200 if ok else 409)

    @app.post("/api/run/stop")
    def api_run_stop():
        ok = controller.stop_run()
        return jsonify({"ok": ok})

    @app.post("/api/run/kill-peer")
    def api_kill_peer():
        data = request.get_json(silent=True) or {}
        peer_id = data.get("peer_id", "random")
        h = controller.active_handle
        if h is None:
            return jsonify({"ok": False, "error": "No active run"}), 400
        if peer_id == "random":
            snap = collector.state.to_snapshot()
            alive = [
                k for k, v in snap.get("nodes", {}).items()
                if k.startswith("l") and not v.get("killed") and not v.get("completed_at")
            ]
            if not alive:
                return jsonify({"ok": False, "error": "No alive leechers"}), 400
            peer_id = random.choice(alive)
        ok = h.kill_peer(peer_id)
        return jsonify({"ok": ok, "peer_id": peer_id})

    @app.post("/api/run/condition")
    def api_run_condition():
        data = request.get_json(silent=True) or {}
        h = controller.active_handle
        if h is None:
            return jsonify({"ok": False, "error": "No active run"}), 400
        rtt_ms = float(data.get("rtt_ms", h.rtt_ms))
        loss_pct = float(data.get("loss_pct", h.loss_pct))
        h.update_condition(rtt_ms, loss_pct)
        return jsonify({"ok": True, "rtt_ms": rtt_ms, "loss_pct": loss_pct})

    @app.post("/api/run/corrupt")
    def api_run_corrupt():
        data = request.get_json(silent=True) or {}
        h = controller.active_handle
        if h is None:
            return jsonify({"ok": False, "error": "No active run"}), 400
        prob = float(data.get("corrupt_prob", 0.0))
        h.update_corrupt(prob)
        return jsonify({"ok": True, "corrupt_prob": prob})

    @app.post("/api/experiments/start")
    def api_exp_start():
        data = request.get_json(silent=True) or {}
        if controller.is_busy():
            return jsonify({"ok": False, "message": "Already running"}), 409

        def _exp_worker():
            from swarm.orchestrator.experiments import run_experiment_matrix

            n_vals = data.get("n_values") or cfg.experiment.n_values
            conds = data.get("conditions") or [c.name for c in cfg.experiment.conditions]
            reps = int(data.get("reps", cfg.experiment.reps))
            quick = bool(data.get("quick", False))
            modes = data.get("modes") or ["cs", "p2p"]
            controller.exp_stop_flag.clear()
            controller.exp_status = {"running": True, "done": 0, "total": len(modes) * len(n_vals) * len(conds) * reps, "current": ""}

            def _progress(done, total, run_id):
                controller.exp_status = {"running": True, "done": done, "total": total, "current": run_id}

            def _on_handle(h):
                controller.active_handle = h
                meta_p = h.run_dir / "run.json"
                meta = json.loads(meta_p.read_text(encoding="utf-8")) if meta_p.exists() else {}
                collector.set_active_run(h.run_id, h.run_dir, meta, status="running")

            try:
                run_experiment_matrix(
                    cfg,
                    backend_name=backend_name,
                    quick=quick,
                    condition_names=conds,
                    n_values=n_vals,
                    reps=reps,
                    modes=modes,
                    stop_event=controller.exp_stop_flag,
                    on_progress=_progress,
                    on_handle=_on_handle,
                )
            finally:
                collector.mark_finished()
                controller.active_handle = None
                controller.exp_status["running"] = False

        t = threading.Thread(target=_exp_worker, daemon=True)
        controller.run_thread = t
        t.start()
        return jsonify({"ok": True})

    @app.post("/api/experiments/stop")
    def api_exp_stop():
        controller.stop_run()
        return jsonify({"ok": True})

    return app


def run_dashboard(
    cfg: AppConfig,
    backend_name: str = "emulation",
    port: int = 8080,
    open_browser: bool = True,
) -> int:
    app = create_dashboard_app(cfg, backend_name=backend_name)
    url = f"http://127.0.0.1:{port}"
    print(f"P2P Swarm Dashboard running at {url} (backend={backend_name})")
    if open_browser:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    try:
        app.run(host="127.0.0.1", port=port, threaded=True, use_reloader=False)
    except KeyboardInterrupt:
        pass
    return 0
