# Automated Software Testing with Pytest (Offline IoT Testing)

## 1. Testing Principles (Task 5)
Automated tests MUST NOT depend on a live MQTT broker, physical Arduino, or external MySQL server:
- Instantiate Flask via `create_app(config=test_cfg, start_mqtt=False, db=sqlite_db)`.
- Inject fixed sample JSON payloads directly into `processor.handle_raw_message(topic, raw_payload)`.
- Use an isolated in-memory SQLite `ParkingDatabase` to verify SQL persistence and duplicate rejection.

## 2. Required Test Coverage (Minimum 10 Meaningful Tests)
1. Valid payload processing and identification of all 3 simulated zones (`zone01`, `zone02`, `zone03`).
2. Storage and retrieval of historical readings by device and time range.
3. Duplicate rejection on identical `(topic, run_id, sequence_number)`.
4. Malformed JSON, empty payload, and non-UTF-8 bytes handled without crashing.
5. Missing required metadata or telemetry fields rejected cleanly.
6. Unsupported MQTT topics (e.g. `group01/industrial/machine01`, `other/topic`) ignored.
7. Flask `/` dashboard and `/health` readiness check returning HTTP 200 with zero sensor data.
8. JSON API responses (`/api/status`, `/api/zones`, `/api/events`, `/api/history`).
9. Group 2 analytics: overall occupancy %, cumulative entry/exit delta calculations, and configurable alert rules (`NEARLY_FULL`, `CRITICAL_FULL`, `EXCESSIVE_QUEUE`, `GATE_FAULT`).
10. Historical Matplotlib PNG endpoints (`/api/plots/occupancy.png`, `/api/plots/queue_flow.png`) returning valid PNG images both when empty and when populated.
