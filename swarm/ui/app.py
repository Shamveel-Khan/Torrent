"""Flask web application for Swarm Lab: live telemetry, control API, and static UI."""

from __future__ import annotations

import json
import logging
from pathlib import Path
import queue
import threading
import time
import webbrowser

from flask import Flask, Response, jsonify, request, send_file

from swarm.common.config import REPO_ROOT, AppConfig
from swarm.ui.manager import SwarmLabManager


def create_swarm_lab_app(cfg: AppConfig, tracker_port: int = 5000) -> tuple[Flask, SwarmLabManager]:
    app = Flask(__name__)
    logging.getLogger("werkzeug").setLevel(logging.WARNING)

    manager = SwarmLabManager(cfg, tracker_port=tracker_port)
    html_path = REPO_ROOT / "Swarm Lab.html"

    subscribers: list[queue.Queue] = []
    sub_lock = threading.Lock()

    def _broadcast_state():
        while True:
            time.sleep(0.4)
            snap = manager.get_snapshot()
            data = json.dumps(snap, separators=(",", ":"))
            with sub_lock:
                dead = []
                for q in subscribers:
                    try:
                        q.put_nowait(data)
                    except queue.Full:
                        dead.append(q)
                for q in dead:
                    subscribers.remove(q)

    bcast_thread = threading.Thread(target=_broadcast_state, daemon=True, name="swarm-ui-broadcast")
    bcast_thread.start()

    @app.get("/")
    def index():
        if html_path.exists():
            return send_file(html_path, mimetype="text/html")
        return "Swarm Lab.html not found", 404

    @app.get("/api/ui/state")
    def api_state():
        return jsonify(manager.get_snapshot())

    @app.get("/api/ui/stream")
    def api_stream():
        q: queue.Queue = queue.Queue(maxsize=10)
        with sub_lock:
            subscribers.append(q)

        def gen():
            # Send initial state immediately
            initial = json.dumps(manager.get_snapshot(), separators=(",", ":"))
            yield f"data: {initial}\n\n"
            try:
                while True:
                    try:
                        data = q.get(timeout=10.0)
                        yield f"data: {data}\n\n"
                    except queue.Empty:
                        yield ": keepalive\n\n"
            finally:
                with sub_lock:
                    if q in subscribers:
                        subscribers.remove(q)

        return Response(gen(), mimetype="text/event-stream")

    @app.post("/api/ui/peer/add")
    def api_peer_add():
        p = manager.add_peer()
        return jsonify({"ok": True, "peer_id": p.id, "snapshot": manager.get_snapshot()})

    @app.post("/api/ui/peer/delete")
    def api_peer_delete():
        data = request.get_json(silent=True) or {}
        pid = data.get("peer_id", "")
        manager.delete_peer(pid)
        return jsonify({"ok": True, "snapshot": manager.get_snapshot()})

    @app.post("/api/ui/peer/kill")
    def api_peer_kill():
        data = request.get_json(silent=True) or {}
        pid = data.get("peer_id", "")
        manager.kill_peer(pid)
        return jsonify({"ok": True, "snapshot": manager.get_snapshot()})

    @app.post("/api/ui/peer/revive")
    def api_peer_revive():
        data = request.get_json(silent=True) or {}
        pid = data.get("peer_id", "")
        manager.revive_peer(pid)
        return jsonify({"ok": True, "snapshot": manager.get_snapshot()})

    @app.post("/api/ui/peer/seed")
    def api_peer_seed():
        data = request.get_json(silent=True) or {}
        pid = data.get("peer_id", "")
        fname = data.get("file", "")
        manager.seed_file(pid, fname)
        return jsonify({"ok": True, "snapshot": manager.get_snapshot()})

    @app.post("/api/ui/peer/download")
    def api_peer_download():
        data = request.get_json(silent=True) or {}
        pid = data.get("peer_id", "")
        fname = data.get("file", "")
        manager.download_file(pid, fname)
        return jsonify({"ok": True, "snapshot": manager.get_snapshot()})

    @app.post("/api/ui/peer/remove-file")
    def api_peer_remove_file():
        data = request.get_json(silent=True) or {}
        pid = data.get("peer_id", "")
        fname = data.get("file", "")
        manager.remove_file(pid, fname)
        return jsonify({"ok": True, "snapshot": manager.get_snapshot()})

    @app.post("/api/ui/peer/delete-chunk")
    def api_peer_delete_chunk():
        data = request.get_json(silent=True) or {}
        pid = data.get("peer_id", "")
        fname = data.get("file", "")
        try:
            c = int(data.get("chunk", -1))
        except (ValueError, TypeError):
            return jsonify({"ok": False, "error": "Invalid chunk"}), 400
        ok = manager.delete_chunk(pid, fname, c)
        return jsonify({"ok": ok, "snapshot": manager.get_snapshot()})

    @app.post("/api/ui/peer/noisy")
    def api_peer_noisy():
        data = request.get_json(silent=True) or {}
        pid = data.get("peer_id", "")
        manager.toggle_noisy(pid)
        return jsonify({"ok": True, "snapshot": manager.get_snapshot()})

    @app.post("/api/ui/config/corrupt")
    def api_config_corrupt():
        data = request.get_json(silent=True) or {}
        prob = float(data.get("corrupt", 40.0))
        manager.set_corrupt_prob(prob)
        return jsonify({"ok": True, "snapshot": manager.get_snapshot()})

    @app.post("/api/ui/config/delay")
    def api_config_delay():
        data = request.get_json(silent=True) or {}
        delay = int(data.get("delay", 3))
        manager.set_delay_level(delay)
        return jsonify({"ok": True, "snapshot": manager.get_snapshot()})

    @app.post("/api/ui/config/auto-heal")
    def api_config_auto_heal():
        data = request.get_json(silent=True) or {}
        auto_heal = data.get("auto_heal")
        if auto_heal is None:
            auto_heal = not manager.auto_heal
        manager.set_auto_heal(bool(auto_heal))
        return jsonify({"ok": True, "auto_heal": manager.auto_heal, "snapshot": manager.get_snapshot()})

    @app.post("/api/ui/file/create")
    def api_file_create():
        data = request.get_json(silent=True) or {}
        try:
            size_mb = int(data.get("size_mb", 10))
        except (ValueError, TypeError):
            size_mb = 10
        name = data.get("name")
        manifest = manager.create_file(size_mb, name)
        return jsonify({
            "ok": True,
            "manifest": {
                "name": manifest.name,
                "size": manifest.size,
                "num_chunks": manifest.num_chunks,
            },
            "snapshot": manager.get_snapshot(),
        })

    @app.post("/api/ui/pause")
    def api_pause():
        data = request.get_json(silent=True) or {}
        paused = data.get("paused")
        if paused is None:
            paused = not manager.paused
        manager.set_paused(bool(paused))
        return jsonify({"ok": True, "paused": manager.paused, "snapshot": manager.get_snapshot()})

    @app.post("/api/ui/reset")
    def api_reset():
        manager.reset()
        return jsonify({"ok": True, "snapshot": manager.get_snapshot()})

    return app, manager


def run_ui(
    cfg: AppConfig,
    port: int = 8080,
    tracker_port: int = 5000,
    open_browser: bool = True,
) -> int:
    app, manager = create_swarm_lab_app(cfg, tracker_port=tracker_port)
    url = f"http://127.0.0.1:{port}"
    print(f"===========================================================")
    print(f" Swarm Lab is running at: {url}")
    print(f" Real Tracker running at:  {manager.tracker_url}")
    print(f" Available test files:     {list(manager.manifests.keys())}")
    print(f"===========================================================")
    if open_browser:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    try:
        app.run(host="127.0.0.1", port=port, threaded=True, use_reloader=False)
    except KeyboardInterrupt:
        pass
    finally:
        manager.close()
    return 0
