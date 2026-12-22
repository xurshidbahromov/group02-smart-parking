# Task 1 — MQTT Data Investigation & Data Dictionary (Group 2)

**Project:** Group 2 — Smart Parking Management  
**MQTT Subscription Prefix:** `group02/#`  
**Simulated Devices (3):**
- `group02/parking/zone01` (`device_id = "zone01"`)
- `group02/parking/zone02` (`device_id = "zone02"`)
- `group02/parking/zone03` (`device_id = "zone03"`)

## Sample JSON Payload (Normal Condition)
```json
{
  "device_id": "zone01",
  "timestamp": "2026-12-21T12:00:00Z",
  "run_id": "run-20261221-01",
  "sequence_number": 42,
  "synthetic": true,
  "capacity": 120,
  "occupied_spaces": 72,
  "free_spaces": 48,
  "occupancy_pct": 60.0,
  "gate_status": "OPEN",
  "waiting_vehicles": 2,
  "entry_count": 310,
  "exit_count": 238,
  "avg_wait_time_sec": 35.5,
  "barrier_cycles": 548,
  "ambient_temp_c": 18.4,
  "sensor_health_pct": 98.5
}
```

## Validation Rules
1. Topic must match `group02/parking/<device_id>`.
2. All 5 shared metadata fields (`device_id`, `timestamp`, `run_id`, `sequence_number`, `synthetic`) must be present with valid types.
3. All 12 telemetry fields must be present and within physical limits (`occupied_spaces <= capacity`, `0 <= occupancy_pct <= 100`, `gate_status` in `{"OPEN", "CLOSED", "FAULT"}`).
4. Duplicate messages sharing `(topic, run_id, sequence_number)` are rejected in both memory and MySQL (`UNIQUE KEY uq_topic_run_seq`).

## Configurable Abnormal Thresholds (`app/config.py`)
| Condition | Default Threshold | Env Variable | Severity |
| :--- | :--- | :--- | :--- |
| Nearly Full Zone | `occupancy_pct >= 85.0%` | `NEARLY_FULL_PCT` | WARNING |
| Critically Full Zone | `occupancy_pct >= 95.0%` | `CRITICAL_FULL_PCT` | CRITICAL |
| Excessive Waiting Queue | `waiting_vehicles >= 8` | `EXCESSIVE_QUEUE_VEHICLES` | WARNING |
| Long Average Wait Time | `avg_wait_time_sec >= 300.0s` | `MAX_WAIT_TIME_SEC` | WARNING |
| Gate Hardware Fault | `gate_status == "FAULT"` | — | CRITICAL |
| Degraded Sensor Health | `sensor_health_pct < 75.0%` | `MIN_SENSOR_HEALTH_PCT` | WARNING |
| Stale Device Data | `age > 10.0s` | `STALE_AFTER_SECONDS` | Stale UI badge |

> **Note:** When the teacher publishes the official MQTT Project Data Dictionary PDF, verify each key in `app/schema.py` — all validation, analytics, database inserts, and tests read field definitions centrally from `app/schema.py`.
