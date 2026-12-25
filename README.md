# Group 2 — Smart Parking Management (`group02/#`)

Real-time IoT Smart Parking monitoring platform built for **Programming with Python (INHA University in Tashkent, 2026)** using **Paho-MQTT (TLS)**, **Flask**, **MySQL 8.4**, **Matplotlib**, **Pytest**, **Docker**, **Jenkins CI/CD**, and a local **RAG + Aider** workflow.

## Architecture & Features
- **Strict MQTT Isolation (`group02/#`):** Connects over TLS (`mqtt.digi2t.uz:8883`, Anonymous) to `zone01`, `zone02`, and `zone03`, validating 5 shared metadata fields + 12 Smart Parking telemetry fields per message (`app/schema.py`).
- **Deduplicated MySQL Storage:** Composite `UNIQUE (topic, run_id, sequence_number)` prevents duplicate inserts in both memory and MySQL 8.4 (`app/database.py`, `db/init.sql`).
- **Analytics & Configurable Alerts:** Computes overall occupancy, cumulative entry/exit changes, net vehicle flow, and threshold alerts (`NEARLY_FULL`, `CRITICAL_FULL`, `EXCESSIVE_QUEUE`, `LONG_DWELL`, `GATE_BLOCKED`, `LOW_SENSOR_BATTERY`) in `app/analytics.py`.
- **Real-Time Web Dashboard & Historical Charts:** Auto-refreshing Flask dashboard (`/`) with online/stale/offline states plus two Matplotlib PNG charts (`/api/plots/occupancy.png`, `/api/plots/queue_flow.png`) supporting zone and time-range filters (`app/web.py`, `app/plots.py`).
- **13 Offline Pytest Unit Tests:** Runs with zero external broker/DB dependency (`tests/`).
- **Local RAG Coding Agent:** `agent.py` + `rag_docs/01..07` powered by Ollama (`nomic-embed-text` + `qwen2.5-coder:3b`) and Aider.
- **Docker & 6-Stage Jenkins CI/CD:** `Dockerfile`, `docker-compose.yml`, and `Jenkinsfile`.

## Quick Start (Docker Compose)
```bash
cp .env.example .env
docker compose up -d --build
```
- **Dashboard:** http://localhost:5005
- **Health Check:** http://localhost:5005/health
- **phpMyAdmin:** http://localhost:8087 (`pythonuser` / `ChangeUserPassword123!`)

## Run Offline Tests
```bash
python -m pytest -v
```

## Local RAG Agent Usage
```bash
python agent.py --index
python agent.py --query "How does Group 2 deduplicate MQTT messages in MySQL?"
python agent.py --files app/models.py --allow-dirty
```

## Team — Group 2
| Member | Role |
|---|---|
| **Xurshidbek Bahromov** | Team Leader — Architecture, MQTT TLS, OOP Models, MySQL, Docker & Jenkins |
| **Barkamol Olimov** | Configurable Settings & Smart Parking Analytics / Alert Engine |
| **Abduvaliev Abdulaziz** | Flask JSON API, Real-Time Web Dashboard & Matplotlib Historical Charts |
| **Sagdulayev Ogabek** | Local RAG Knowledge Base (`rag_docs/`) & AI Coding Agent (`agent.py`) |
| **Rustamov Azizbek** | 13 Offline Pytest Unit Tests & Project Documentation |

See [docs/project_report.md](docs/project_report.md) and [docs/data_dictionary.md](docs/data_dictionary.md) for full technical documentation and verified screenshots.
