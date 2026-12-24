# JSON Data Processing & Group 2 Smart Parking MQTT Data Dictionary

## 1. Assigned MQTT Topics (Group 2)
- **Subscription Prefix:** `group02/#`
- **Three Simulated Devices:**
  1. `group02/parking/zone01` (`device_id`: `zone01`)
  2. `group02/parking/zone02` (`device_id`: `zone02`)
  3. `group02/parking/zone03` (`device_id`: `zone03`)

## 2. Shared Metadata Fields (5 Required)
| Field | Type | Description |
| :--- | :--- | :--- |
| `device_id` | `str` | Unique simulated zone identifier (`zone01`, `zone02`, `zone03`) |
| `timestamp` | `str` | ISO-8601 UTC timestamp of measurement |
| `run_id` | `str` | Simulation run identifier (used with `topic` & `sequence_number` for deduplication) |
| `sequence_number` | `int` | Monotonic non-negative message sequence counter per run |
| `synthetic` | `bool` | Synthetic classroom data flag (`true`) |

## 3. Telemetry Fields (12 Required per Device)
| # | JSON Key | Type | Unit | Validation Rule |
| :---: | :--- | :--- | :--- | :--- |
| 1 | `capacity` | `int` | spaces | `1 <= value <= 10000` |
| 2 | `occupied_spaces` | `int` | spaces | `0 <= occupied_spaces <= capacity` |
| 3 | `free_spaces` | `int` | spaces | `0 <= value <= 10000` |
| 4 | `occupancy_pct` | `float` | % | `0.0 <= value <= 100.0` |
| 5 | `gate_status` | `str` | — | `"OPEN"`, `"CLOSED"`, or `"FAULT"` |
| 6 | `waiting_vehicles` | `int` | vehicles | `0 <= value <= 500` |
| 7 | `entry_count` | `int` | vehicles | `>= 0` (cumulative counter) |
| 8 | `exit_count` | `int` | vehicles | `>= 0` (cumulative counter) |
| 9 | `avg_wait_time_sec` | `float` | s | `0.0 <= value <= 7200.0` |
| 10 | `barrier_cycles` | `int` | cycles | `>= 0` |
| 11 | `ambient_temp_c` | `float` | °C | `-40.0 <= value <= 80.0` |
| 12 | `sensor_health_pct` | `float` | % | `0.0 <= value <= 100.0` |

## 4. Group 2 Indicators & Threshold Alerts
- **Overall Occupancy (%):** `sum(occupied_spaces) / sum(capacity) * 100`
- **Entry/Exit Changes:** Difference between latest and baseline cumulative `entry_count` / `exit_count`.
- **Configurable Alerts:** `NEARLY_FULL` (`>= 85%`), `CRITICAL_FULL` (`>= 95%`), `EXCESSIVE_QUEUE` (`>= 8` vehicles), `LONG_WAIT` (`>= 300s`), `GATE_FAULT`, `LOW_SENSOR_HEALTH` (`< 75%`).
