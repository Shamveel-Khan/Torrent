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


def create_swarm_lab_app(
    cfg: AppConfig,
    tracker_port: int = 5000,
    bind_host: str = "0.0.0.0",
) -> tuple[Flask, SwarmLabManager]:
    app = Flask(__name__)
    logging.getLogger("werkzeug").setLevel(logging.WARNING)

    manager = SwarmLabManager(cfg, tracker_port=tracker_port, bind_host=bind_host)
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

    def _caller_peer() -> str:
        return (request.headers.get("X-Swarm-Peer") or "").strip()

    def _forbid_if_not_own(target_pid: str):
        caller = _caller_peer()
        if caller and caller != target_pid:
            return jsonify({"ok": False, "error": f"Forbidden: you can only control your own peer ({caller})"}), 403
        return None

    def _forbid_if_peer():
        caller = _caller_peer()
        if caller:
            return jsonify({"ok": False, "error": f"Forbidden: peer {caller} cannot modify swarm-wide settings"}), 403
        return None

    @app.post("/api/ui/peer/add")
    def api_peer_add():
        err = _forbid_if_peer()
        if err:
            return err
        p = manager.add_peer()
        return jsonify({"ok": True, "peer_id": p.id, "snapshot": manager.get_snapshot()})

    @app.post("/api/ui/peer/delete")
    def api_peer_delete():
        data = request.get_json(silent=True) or {}
        pid = data.get("peer_id", "")
        err = _forbid_if_not_own(pid)
        if err:
            return err
        manager.delete_peer(pid)
        return jsonify({"ok": True, "snapshot": manager.get_snapshot()})

    @app.post("/api/ui/peer/kill")
    def api_peer_kill():
        data = request.get_json(silent=True) or {}
        pid = data.get("peer_id", "")
        err = _forbid_if_not_own(pid)
        if err:
            return err
        manager.kill_peer(pid)
        return jsonify({"ok": True, "snapshot": manager.get_snapshot()})

    @app.post("/api/ui/peer/revive")
    def api_peer_revive():
        data = request.get_json(silent=True) or {}
        pid = data.get("peer_id", "")
        err = _forbid_if_not_own(pid)
        if err:
            return err
        manager.revive_peer(pid)
        return jsonify({"ok": True, "snapshot": manager.get_snapshot()})

    @app.post("/api/ui/peer/seed")
    def api_peer_seed():
        data = request.get_json(silent=True) or {}
        pid = data.get("peer_id", "")
        err = _forbid_if_not_own(pid)
        if err:
            return err
        fname = data.get("file", "")
        manager.seed_file(pid, fname)
        return jsonify({"ok": True, "snapshot": manager.get_snapshot()})

    @app.post("/api/ui/peer/download")
    def api_peer_download():
        data = request.get_json(silent=True) or {}
        pid = data.get("peer_id", "")
        err = _forbid_if_not_own(pid)
        if err:
            return err
        fname = data.get("file", "")
        manager.download_file(pid, fname)
        return jsonify({"ok": True, "snapshot": manager.get_snapshot()})

    @app.post("/api/ui/peer/remove-file")
    def api_peer_remove_file():
        data = request.get_json(silent=True) or {}
        pid = data.get("peer_id", "")
        err = _forbid_if_not_own(pid)
        if err:
            return err
        fname = data.get("file", "")
        manager.remove_file(pid, fname)
        return jsonify({"ok": True, "snapshot": manager.get_snapshot()})

    @app.post("/api/ui/peer/delete-chunk")
    def api_peer_delete_chunk():
        data = request.get_json(silent=True) or {}
        pid = data.get("peer_id", "")
        err = _forbid_if_not_own(pid)
        if err:
            return err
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
        err = _forbid_if_not_own(pid)
        if err:
            return err
        manager.toggle_noisy(pid)
        return jsonify({"ok": True, "snapshot": manager.get_snapshot()})

    @app.post("/api/ui/config/corrupt")
    def api_config_corrupt():
        err = _forbid_if_peer()
        if err:
            return err
        data = request.get_json(silent=True) or {}
        # Accept either "prob" (from slider) or "corrupt" (legacy key)
        if "prob" in data:
            prob = float(data["prob"])
        else:
            prob = float(data.get("corrupt", manager.corrupt_prob_pct))
        manager.set_corrupt_prob(prob)
        return jsonify({"ok": True, "corrupt": manager.corrupt_prob_pct, "snapshot": manager.get_snapshot()})

    @app.post("/api/ui/config/delay")
    def api_config_delay():
        err = _forbid_if_peer()
        if err:
            return err
        data = request.get_json(silent=True) or {}
        delay = int(data.get("delay", 3))
        manager.set_delay_level(delay)
        return jsonify({"ok": True, "snapshot": manager.get_snapshot()})

    @app.post("/api/ui/config/auto-heal")
    def api_config_auto_heal():
        err = _forbid_if_peer()
        if err:
            return err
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
        caller = _caller_peer()
        seed_peers = [caller] if caller else data.get("seed_peers")
        manifest = manager.create_file(size_mb, name, seed_peers=seed_peers)
        return jsonify({
            "ok": True,
            "manifest": {
                "name": manifest.name,
                "size": manifest.size,
                "num_chunks": manifest.num_chunks,
            },
            "snapshot": manager.get_snapshot(),
        })

    @app.post("/api/ui/file/upload")
    def api_file_upload():
        f = request.files.get("file")
        if not f or not f.filename:
            return jsonify({"ok": False, "error": "No file selected"}), 400
        name = request.form.get("name")
        caller = _caller_peer()
        if caller:
            seed_peers = [caller]
        else:
            raw_peers = request.form.get("seed_peers")
            seed_peers = None
            if raw_peers is not None:
                try:
                    parsed = json.loads(raw_peers)
                    if isinstance(parsed, list):
                        seed_peers = [str(x) for x in parsed]
                except Exception:
                    seed_peers = [x.strip() for x in raw_peers.split(",") if x.strip()]
        try:
            manifest = manager.import_uploaded_file(f, name=name, seed_peers=seed_peers)
        except Exception as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400
        return jsonify({
            "ok": True,
            "manifest": {
                "name": manifest.name,
                "size": manifest.size,
                "num_chunks": manifest.num_chunks,
            },
            "snapshot": manager.get_snapshot(),
        })

    @app.post("/api/ui/file/import-path")
    def api_file_import_path():
        data = request.get_json(silent=True) or {}
        src_path = (data.get("path") or "").strip()
        if not src_path:
            return jsonify({"ok": False, "error": "File path is required"}), 400
        name = data.get("name")
        caller = _caller_peer()
        seed_peers = [caller] if caller else data.get("seed_peers")
        try:
            manifest = manager.import_file_from_path(src_path, name=name, seed_peers=seed_peers)
        except Exception as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400
        return jsonify({
            "ok": True,
            "manifest": {
                "name": manifest.name,
                "size": manifest.size,
                "num_chunks": manifest.num_chunks,
            },
            "snapshot": manager.get_snapshot(),
        })

    @app.post("/api/ui/file/delete")
    def api_file_delete():
        err = _forbid_if_peer()
        if err:
            return err
        data = request.get_json(silent=True) or {}
        filename = data.get("file", "")
        ok = manager.delete_swarm_file(filename)
        return jsonify({"ok": ok, "snapshot": manager.get_snapshot()})

    @app.get("/api/ui/peer/file-download")
    def api_peer_file_download():
        peer_id = request.args.get("peer_id", "")
        filename = request.args.get("file", "")
        path = manager.get_peer_file_path(peer_id, filename)
        if not path or not path.exists():
            return jsonify({"ok": False, "error": "File not found on peer"}), 404
        return send_file(path, as_attachment=True, download_name=filename)

    @app.post("/api/ui/external/join")
    def api_external_join():
        data = request.get_json(silent=True) or {}
        peer_id = data.get("peer_id")
        network_scope = data.get("network_scope", "lan")
        forwarded = request.headers.get("X-Forwarded-For", "").split(",")[0].strip()
        client_ip = forwarded or (request.remote_addr or "")
        peer = manager.register_external_peer(
            peer_id=peer_id,
            client_ip=client_ip,
            network_scope=network_scope,
        )
        return jsonify({
            "ok": True,
            "peer_id": peer.id,
            "group": peer.group,
            "network_scope": peer.network_scope,
            "snapshot": manager.get_snapshot(),
        })

    @app.get("/api/ui/manifests")
    def api_manifests_list():
        return jsonify({
            "ok": True,
            "tracker_url": f"http://{manager.lan_ip}:{manager.actual_tracker_port}",
            "manifests": [
                {
                    "name": m.name,
                    "size": m.size,
                    "chunk_size": m.chunk_size,
                    "num_chunks": m.num_chunks,
                    "file_id": m.file_id,
                    "manifest_url": f"/api/ui/manifest/{m.name}",
                }
                for m in manager.manifests.values()
            ],
        })

    @app.get("/api/ui/manifest/<path:filename>")
    def api_manifest_download(filename: str):
        path = manager.get_manifest_path(filename)
        if not path:
            return jsonify({"ok": False, "error": "Manifest not found"}), 404
        return send_file(path, as_attachment=True, download_name=path.name)

    @app.post("/api/ui/pause")
    def api_pause():
        err = _forbid_if_peer()
        if err:
            return err
        data = request.get_json(silent=True) or {}
        paused = data.get("paused")
        if paused is None:
            paused = not manager.paused
        manager.set_paused(bool(paused))
        return jsonify({"ok": True, "paused": manager.paused, "snapshot": manager.get_snapshot()})

    @app.post("/api/ui/reset")
    def api_reset():
        err = _forbid_if_peer()
        if err:
            return err
        manager.reset()
        return jsonify({"ok": True, "snapshot": manager.get_snapshot()})

    return app, manager


def run_ui(
    cfg: AppConfig,
    host: str = "0.0.0.0",
    port: int = 8080,
    tracker_port: int = 5000,
    open_browser: bool = True,
) -> int:
    app, manager = create_swarm_lab_app(cfg, tracker_port=tracker_port, bind_host=host)
    local_url = f"http://127.0.0.1:{port}"
    lan_url = f"http://{manager.lan_ip}:{port}"
    print(f"===========================================================")
    print(f" Swarm Lab (Local):   {local_url}")
    if host == "0.0.0.0" or host == manager.lan_ip:
        print(f" Swarm Lab (Network): {lan_url}  <-- open on phone / other PCs")
    print(f" Real Tracker:        http://{manager.lan_ip}:{manager.actual_tracker_port}")
    print(f" Available files:     {list(manager.manifests.keys())}")
    print(f"===========================================================")
    if open_browser:
        threading.Timer(1.0, lambda: webbrowser.open(local_url)).start()
    try:
        app.run(host=host, port=port, threaded=True, use_reloader=False)
    except KeyboardInterrupt:
        pass
    finally:
        manager.close()
    return 0
