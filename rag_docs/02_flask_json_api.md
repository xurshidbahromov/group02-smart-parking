# Flask Web Application Development & JSON APIs

## 1. Application Factory Pattern
Use a `create_app(config=None, start_mqtt=True, db=None)` factory in `app/web.py`:
- In production (`run.py`), `start_mqtt=True` starts the background MQTT thread.
- In automated tests (`pytest`) and Jenkins checks, `start_mqtt=False` lets `app.test_client()` test every route completely offline without a live broker.

## 2. Required Endpoints (Group 2 Smart Parking)
- `GET /` — Renders `app/templates/index.html` with auto-refreshing Fetch API polling (`setInterval` every 2s).
- `GET /health` — Returns HTTP `200` JSON (`{"status": "ok", ...}`) without requiring live MQTT data (used by Jenkins Verify stage).
- `GET /api/status` — Returns MQTT connection status, message/duplicate/malformed counters, and public config.
- `GET /api/zones` — Returns all 3 simulated zones (`zone01`, `zone02`, `zone03`), all 12 telemetry fields, metadata, stale status, and overall occupancy KPIs.
- `GET /api/events` — Returns abnormal condition event history (filtered optionally by `device` and `limit`).
- `GET /api/plots/occupancy.png?device=all&minutes=60` — Matplotlib PNG historical occupancy chart.
- `GET /api/plots/queue_flow.png?device=all&minutes=60` — Matplotlib PNG waiting queue & entry/exit flow chart.

## 3. Resilience Rules
- Always return valid JSON with `jsonify(...)` and explicit HTTP status codes.
- Remain operational when no sensor data has arrived yet (`status="unavailable"`, `overall_occupancy_pct=0.0`).
- Disable caching (`Cache-Control: no-store`) for live telemetry and dynamic chart endpoints.
