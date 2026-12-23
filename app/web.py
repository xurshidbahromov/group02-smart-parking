"""Flask Web Application & JSON API for Group 2 Smart Parking Management.

Author: Abduvaliev Abdulaziz (Flask Web Dashboard & Matplotlib Plots)
"""

from __future__ import annotations

from typing import Any

from flask import Flask, Response, jsonify, render_template, request

from app.analytics import ParkingAnalytics
from app.config import AppConfig, load_config
from app.database import ParkingDatabase
from app.models import ParkingState
from app.mqtt_client import SmartParkingMQTTClient, SmartParkingProcessor
from app.plots import render_occupancy_chart, render_queue_and_flow_chart


def _parse_minutes(raw: str | None) -> int | None:
    if not raw or raw.lower() == "all":
        return None
    try:
        val = int(raw)
        return val if val > 0 else None
    except ValueError:
        return 60


def create_app(
    config: AppConfig | None = None,
    start_mqtt: bool = True,
    db: ParkingDatabase | None = None,
) -> Flask:
    """Application factory supporting isolated offline testing (start_mqtt=False)."""
    cfg = config or load_config()
    state = ParkingState(stale_after_seconds=cfg.stale_after_seconds)
    analytics = ParkingAnalytics(cfg)
    database = db if db is not None else ParkingDatabase(cfg)
    processor = SmartParkingProcessor(cfg, state, analytics, db=database)
    mqtt_client = SmartParkingMQTTClient(cfg, processor) if start_mqtt else None

    app = Flask(__name__, template_folder="templates")
    app.extensions["parking"] = {
        "config": cfg,
        "state": state,
        "analytics": analytics,
        "db": database,
        "processor": processor,
        "mqtt_client": mqtt_client,
    }

    if mqtt_client is not None:
        mqtt_client.start()

    @app.get("/")
    def index() -> str:
        return render_template("index.html", group_prefix=cfg.mqtt_topic_prefix)

    @app.get("/health")
    def health() -> Any:
        """HTTP readiness endpoint (does NOT require live MQTT messages)."""
        return jsonify(
            {
                "status": "ok",
                "service": "group02-smart-parking",
                "mqtt_connection": state.connection_status,
                "total_messages": state.total_messages,
            }
        ), 200

    @app.get("/api/status")
    def api_status() -> Any:
        payload = state.get_status_snapshot()
        payload["config"] = cfg.to_public_dict()
        return jsonify(payload), 200

    @app.get("/api/zones")
    def api_zones() -> Any:
        zones = state.get_zones_snapshot()
        summary = analytics.compute_overall_summary(zones)
        return jsonify(
            {
                "status": state.get_status_snapshot(),
                "summary": summary,
                "zones": zones,
                "thresholds": cfg.to_public_dict()["thresholds"],
            }
        ), 200

    @app.get("/api/events")
    def api_events() -> Any:
        device = request.args.get("device", "all")
        try:
            limit = max(1, min(200, int(request.args.get("limit", "50"))))
        except ValueError:
            limit = 50

        # Prefer persistent DB events if available, otherwise fall back to memory
        events = database.query_events(device_id=device, limit=limit) if database else []
        if not events:
            mem_events = state.get_events_snapshot(limit=limit)
            if device and device != "all":
                mem_events = [e for e in mem_events if e["device_id"] == device]
            events = mem_events

        return jsonify({"count": len(events), "events": events}), 200

    @app.get("/api/history")
    def api_history() -> Any:
        device = request.args.get("device", "all")
        minutes = _parse_minutes(request.args.get("minutes", "60"))
        rows = database.query_readings(device_id=device, minutes=minutes) if database else []
        return jsonify({"device": device, "minutes": minutes, "count": len(rows), "readings": rows}), 200

    @app.get("/api/plots/occupancy.png")
    def plot_occupancy() -> Response:
        device = request.args.get("device", "all")
        minutes = _parse_minutes(request.args.get("minutes", "60"))
        rows = database.query_readings(device_id=device, minutes=minutes) if database else []
        png = render_occupancy_chart(
            rows,
            device_filter=device,
            minutes=minutes,
            nearly_full_pct=cfg.nearly_full_pct,
        )
        return Response(png, mimetype="image/png", headers={"Cache-Control": "no-store"})

    @app.get("/api/plots/queue_flow.png")
    def plot_queue_flow() -> Response:
        device = request.args.get("device", "all")
        minutes = _parse_minutes(request.args.get("minutes", "60"))
        rows = database.query_readings(device_id=device, minutes=minutes) if database else []
        png = render_queue_and_flow_chart(
            rows,
            device_filter=device,
            minutes=minutes,
            excessive_queue=cfg.excessive_queue_vehicles,
        )
        return Response(png, mimetype="image/png", headers={"Cache-Control": "no-store"})

    return app
