# Project Report — Group 2: Smart Parking Management

**Course:** Programming with Python — INHA University in Tashkent (2026)  
**Instructor:** Dr. Mansur Asranov  
**Group:** Group 2 — Smart Parking Management (`group02/#`)  
**GitHub Repository:** https://github.com/xurshidbahromov/group02-smart-parking  

---

## 1. Team Members & Contributions

All 5 members committed Python code and documentation under their own GitHub accounts and used the local RAG + Aider (`qwen2.5-coder:3b`) workflow:

1. **Xurshidbek Bahromov (Team Leader — `xurshidbahromov`)**  
   - Designed the modular OOP architecture and thread-safe domain state (`app/models.py`, `app/schema.py`).
   - Built the Paho-MQTT v2 TLS subscriber (`app/mqtt_client.py`) strictly isolated to `group02/#` with automatic reconnect and fault tolerance.
   - Implemented MySQL 8.4 / SQLite persistence with deduplication (`app/database.py`, `db/init.sql`).
   - Configured Docker containerization (`Dockerfile`, `docker-compose.yml`), 6-stage Jenkins CI/CD (`Jenkinsfile`), and led PR reviews/merges and final alignment with `mqtt.digi2t.uz:8883`.
2. **Barkamol Olimov (`Barko-07`)**  
   - Implemented environment-driven configuration (`app/config.py`) with zero hardcoded secrets.
   - Built the Smart Parking analytics & configurable alert engine (`app/analytics.py`) computing overall occupancy across all 3 zones, cumulative entry/exit deltas, net vehicle flow, and threshold-based alerts (`NEARLY_FULL`, `CRITICAL_FULL`, `EXCESSIVE_QUEUE`, `LONG_DWELL`, `GATE_BLOCKED`, `LOW_SENSOR_BATTERY`).
3. **Abduvaliev Abdulaziz (`Abduvaliyevabdulaziz`)**  
   - Built the Flask web application and JSON API endpoints (`/`, `/health`, `/api/status`, `/api/zones`, `/api/events`, `/api/plots/*.png`) in `app/web.py`.
   - Designed the auto-refreshing real-time web dashboard (`app/templates/index.html`) with live broker status, per-zone online/stale/offline indicators, and event history.
   - Implemented two thread-safe headless Matplotlib historical charts (`app/plots.py`) supporting device and time-range selection.
4. **Sagdulayev Ogabek (`sagdullayevogabek2`)**  
   - Adapted the local RAG coding agent (`agent.py`) with Ollama `nomic-embed-text` embeddings + TF-IDF fallback and Aider (`qwen2.5-coder:3b`) integration.
   - Authored technical RAG documentation (`rag_docs/01..07`) and implemented the RAG knowledge-base inspection utilities (`app/rag_stats.py`).
5. **Rustamov Azizbek (`azzDev-cmd`)**  
   - Authored the 13-test offline Pytest suite (`tests/conftest.py`, `tests/test_mqtt.py`, `tests/test_analytics.py`, `tests/test_web.py`) running with in-memory SQLite and fixed JSON payloads (zero dependency on live MQTT or external MySQL).
   - Authored project documentation and test verification checklists (`docs/project_report.md`).

---

## 2. System Architecture & Live MQTT Integration

- **Broker:** `mqtt.digi2t.uz` (configured via `MQTT_BROKER` env var)
- **Port & Security:** `8883` with TLS (`MQTT_USE_TLS=true`, `ssl.CERT_REQUIRED`), Anonymous authentication
- **Subscription Scope:** `group02/#` only (messages from any other group/topic are ignored and counted)
- **Simulated Devices (3):** `group02/parking/zone01`, `group02/parking/zone02`, `group02/parking/zone03`
- **Payload Schema:** 5 shared metadata fields (`device_id`, `timestamp`, `run_id`, `sequence`, `synthetic`) + 12 Smart Parking telemetry fields (`capacity`, `occupied_spaces`, `free_spaces`, `occupancy_percent`, `entries_total`, `exits_total`, `vehicle_distance_cm`, `average_dwell_minutes`, `gate_open`, `sensor_battery_percent`, `ambient_light_lux`, `queue_length`).

```text
Teacher MQTT Broker (mqtt.digi2t.uz:8883 TLS, group02/#)
        │
        ▼  Paho-MQTT v2 (auto-reconnect, thread-safe Lock)
SmartParkingProcessor ──► Schema Validation (5 metadata + 12 telemetry fields)
        │
        ├──► ParkingAnalytics  (Overall Occupancy, Entry/Exit Δ, 6 Alert Rules)
        ├──► ParkingState      (In-memory Live Snapshot + Stale/Offline Detection)
        └──► ParkingDatabase   (MySQL 8.4: UNIQUE(topic, run_id, sequence_number))
                    │
                    ▼
Flask Web Server (/, /health, /api/zones, /api/status, /api/events, /api/plots/*.png)
```

---

## 3. Local RAG & AI-Assisted Development Evidence (Task 3)

Knowledge base indexed locally with Ollama `nomic-embed-text` across `rag_docs/01..07` (7 technical documents covering Paho-MQTT, Flask JSON API, Data Dictionary, Thread Safety, MySQL & Matplotlib, Pytest, and Docker/Jenkins CI/CD).

Verified retrieval output (`python agent.py --query "How does Group 2 deduplicate MQTT messages in MySQL?"`):

```text
Retrieved (score=0.724): rag_docs/03_json_and_data_dictionary.md
Retrieved (score=0.711): rag_docs/05_mysql_and_matplotlib.md
Retrieved (score=0.686): rag_docs/01_paho_mqtt.md
Retrieved (score=0.675): rag_docs/01_paho_mqtt.md
Saved retrieved context to rag_context.md
```

Each team member used `python agent.py --files <target> --allow-dirty` with Aider (`ollama_chat/qwen2.5-coder:3b`) and human-approved Git commits before pushing to GitHub.

---

## 4. Automated Offline Testing Evidence (Task 6)

All **13 / 13** Pytest tests run completely offline without a live MQTT broker or MySQL server (`python -m pytest -v`):

```text
tests/test_analytics.py::test_overall_occupancy_and_cumulative_entry_exit_changes PASSED [  7%]
tests/test_analytics.py::test_nearly_full_and_excessive_queue_alerts PASSED              [ 15%]
tests/test_analytics.py::test_critical_full_gate_blocked_and_low_battery_alerts PASSED   [ 23%]
tests/test_analytics.py::test_normal_reading_triggers_no_alerts PASSED                   [ 30%]
tests/test_mqtt.py::test_valid_payload_processing_and_three_devices PASSED               [ 38%]
tests/test_mqtt.py::test_storage_retrieval_and_duplicate_handling PASSED                 [ 46%]
tests/test_mqtt.py::test_malformed_json_and_invalid_utf8_do_not_crash PASSED             [ 53%]
tests/test_mqtt.py::test_missing_required_fields_rejected PASSED                         [ 61%]
tests/test_mqtt.py::test_unsupported_mqtt_topics_ignored PASSED                          [ 69%]
tests/test_web.py::test_flask_dashboard_and_health_without_live_mqtt PASSED              [ 76%]
tests/test_web.py::test_api_zones_and_status_json_responses PASSED                       [ 84%]
tests/test_web.py::test_api_events_returns_recorded_alerts PASSED                        [ 92%]
tests/test_web.py::test_matplotlib_historical_plots_empty_and_populated PASSED           [100%]

============================== 13 passed in 0.30s ==============================
```

---

## 5. Live Dashboard, Historical Charts & MySQL Evidence (Tasks 4 & 5)

### Live Smart Parking Management Dashboard (`http://localhost:5005`)
Connected live to `mqtt.digi2t.uz:8883` (TLS) with all 3 zones online, 0 malformed messages, real-time KPIs, event history, and auto-refreshing charts:

![Live Smart Parking Dashboard](screenshots/01_live_dashboard.png)

### Historical Visualization #1 — Occupancy Rate (%) Over Time
![Historical Occupancy Chart](screenshots/02_chart_occupancy.png)

### Historical Visualization #2 — Waiting Queue & Entry/Exit Flow
![Historical Queue and Flow Chart](screenshots/03_chart_queue_flow.png)

### Running Docker Containers (`docker ps`)
```text
NAMES                       STATUS                PORTS
group02-smart-parking-app   Up 4 minutes          127.0.0.1:5006->5000/tcp
group02-smart-parking       Up 4 hours            127.0.0.1:5005->5000/tcp
group02-phpmyadmin          Up 4 days             127.0.0.1:8087->80/tcp
group02-mysql               Up 4 days (healthy)   127.0.0.1:3308->3306/tcp
```

---

## 6. Jenkins CI/CD Pipeline Evidence (Task 7)

All 6 pipeline stages (`Checkout → Syntax Check → Automated Tests → Build Docker Image → Deploy Container → Verify HTTP Availability`) passed in **43 seconds**, verifying `/health` and `/api/zones` without requiring live MQTT data:

![Jenkins 6-Stage Green Pipeline](screenshots/04_jenkins_pipeline_green.jpg)

---

> *Educational simulation using synthetic classroom data — not intended for real industrial or traffic control.*
