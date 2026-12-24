# Project Report — Group 2: Smart Parking Management

**Course:** Programming with Python — INHA University in Tashkent (2026)  
**Instructor:** Dr. Mansur Asranov  
**Group:** Group 2 (`group02/#`)  
**Repository:** `<INSERT_GITHUB_REPO_URL>`

## 1. Team Contributions
1. **Xurshidbek Bahromov (Team Leader):** Designed the modular OOP architecture, implemented thread-safe Paho-MQTT subscription/reconnection (`app/mqtt_client.py`, `app/models.py`, `app/schema.py`), built MySQL deduplicated storage (`app/database.py`, `db/init.sql`), and configured Docker & the 6-stage Jenkins CI/CD pipeline (`Dockerfile`, `docker-compose.yml`, `Jenkinsfile`).
2. **Barkamol Olimov:** Implemented configurable environment-driven thresholds (`app/config.py`) and Smart Parking analytics (`app/analytics.py`) calculating overall occupancy, cumulative entry/exit deltas, and abnormal alerts (`NEARLY_FULL`, `CRITICAL_FULL`, `EXCESSIVE_QUEUE`, `LONG_WAIT`, `GATE_FAULT`, `LOW_SENSOR_HEALTH`).
3. **Abduvaliev Abdulaziz:** Developed the Flask JSON API (`app/web.py`), auto-refreshing real-time dashboard (`app/templates/index.html`) with stale/unavailable indicators, and two headless Matplotlib historical charts (`app/plots.py`) with device and time-range selection.
4. **Sagdulayev Ogabek:** Adapted `agent.py` for Group 2 Smart Parking, authored 6 technical RAG knowledge documents (`rag_docs/*.md`), rebuilt the vector/TF-IDF index, and configured Ollama/Aider development prompts and human-approved Git workflows.
5. **Rustamov Azizbek:** Built the 13-test offline Pytest suite (`tests/conftest.py`, `tests/test_mqtt.py`, `tests/test_analytics.py`, `tests/test_web.py`), validated fault-tolerance scenarios without live MQTT, and authored project documentation (`README.md`, `docs/project_report.md`).

## 2. System Architecture
```
Teacher MQTT Broker (group02/#)
        │
        ▼ (Paho-MQTT v2, auto-reconnect, thread-safe Lock)
SmartParkingProcessor ──► Schema Validation (5 metadata + 12 telemetry fields)
        │
        ├──► ParkingAnalytics (Overall Occupancy, Entry/Exit Δ, Threshold Alerts)
        ├──► ParkingState (Live Dashboard Snapshot + Stale Detection)
        └──► ParkingDatabase (MySQL: UNIQUE(topic, run_id, sequence_number))
                    │
                    ▼
Flask Web Server (/ , /health, /api/zones, /api/events, /api/plots/*.png)
```

## 3. Evidence Checklist (Attach Screenshots Before Final Submission)
- [ ] `python agent.py --index` and `python agent.py --query "..."` retrieval output
- [ ] `pytest -v` showing all 13/13 offline tests passing
- [ ] Jenkins 6-stage pipeline green execution + HTTP `/health` verification log
- [ ] Docker container running (`docker ps`) + live Smart Parking Dashboard displaying teacher MQTT data & both Matplotlib charts
- [ ] phpMyAdmin showing deduplicated `parking_readings` and `parking_events` rows

> *Educational simulation using synthetic classroom data — not intended for real industrial or traffic control.*
