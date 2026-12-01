"""Flask HTTP tracker application (TCP 5000)."""

from __future__ import annotations

import logging
from pathlib import Path
import threading
import time

from flask import Flask, jsonify, request

from swarm.common.config import AppConfig
from swarm.common.telemetry import TelemetryWriter
from swarm.tracker.state import SwarmTable


def create_tracker_app(
    cfg: AppConfig,
    telemetry: TelemetryWriter | None = None,
) -> tuple[Flask, SwarmTable, threading.Event]:
    app = Flask(__name__)
    logging.getLogger("werkzeug").setLevel(logging.WARNING)

    table = SwarmTable(
        announce_interval=cfg.tracker.announce_interval,
        peer_timeout=cfg.tracker.peer_timeout,
        max_peers_returned=cfg.tracker.max_peers_returned,
    )
    stop_event = threading.Event()

    def _expiry_loop() -> None:
        while not stop_event.wait(1.0):
            expired = table.expire_stale()
            if expired and telemetry is not None:
                telemetry.emit(
                    "tracker",
                    peers=table.snapshot_all(),
                    expired=[{"file_id": f, "peer_id": p} for f, p in expired],
                )

    expiry_thread = threading.Thread(target=_expiry_loop, daemon=True, name="tracker-expiry")
    expiry_thread.start()

    @app.get("/health")
    def health():
        return "ok", 200

    @app.get("/api/swarm")
    def api_swarm():
        return jsonify(table.snapshot_all())

    @app.get("/announce")
    def announce():
        file_id = request.args.get("file_id", "")
        peer_id = request.args.get("peer_id", "")
        if not file_id or not peer_id:
            return jsonify({"error": "file_id and peer_id are required"}), 400

        ip = request.args.get("ip") or request.remote_addr or "127.0.0.1"
        try:
            port = int(request.args.get("port", "6881"))
            uploaded = int(request.args.get("uploaded", "0"))
            downloaded = int(request.args.get("downloaded", "0"))
            left = int(request.args.get("left", "0"))
        except ValueError:
            return jsonify({"error": "invalid integer parameter"}), 400

        group = request.args.get("group", "B")
        event = request.args.get("event", "")
        bitfield = request.args.get("bitfield", "")

        resp, snapshot = table.announce(
            file_id=file_id,
            peer_id=peer_id,
            ip=ip,
            port=port,
            group=group,
            event=event,
            uploaded=uploaded,
            downloaded=downloaded,
            left=left,
            bitfield=bitfield,
        )
        if telemetry is not None:
            telemetry.emit(
                "tracker",
                event=event or "heartbeat",
                peer_id=peer_id,
                peers=snapshot,
                expired=[],
            )
        print(f"[tracker] Announce from '{peer_id}' ({ip}:{port}, left={left} bytes, event='{event or 'heartbeat'}') -> returned {len(resp.get('peers', []))} peers", flush=True)
        return jsonify(resp)

    return app, table, stop_event


def run_tracker(
    cfg: AppConfig,
    host: str | None = None,
    port: int | None = None,
    telemetry_path: Path | None = None,
) -> int:
    telemetry = TelemetryWriter(telemetry_path, "tracker") if telemetry_path else None
    app, _table, stop_event = create_tracker_app(cfg, telemetry)
    bind_host = host or cfg.tracker.host
    bind_port = port or cfg.tracker.port
    print(f"[tracker] Starting Tracker HTTP service on http://{bind_host}:{bind_port}", flush=True)
    try:
        if telemetry:
            telemetry.emit("event", name="started", host=bind_host, port=bind_port)
        app.run(host=bind_host, port=bind_port, threaded=True, use_reloader=False)
    except KeyboardInterrupt:
        pass
    finally:
        stop_event.set()
        if telemetry:
            telemetry.emit("event", name="stopped")
            telemetry.close()
    return 0
