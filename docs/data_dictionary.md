# Group 2 — Smart Parking Management Data Dictionary

- **MQTT Broker**: `mqtt.digi2t.uz` (configured via `MQTT_BROKER` env var)
- **TCP Port**: `8883` (TLS encryption, `MQTT_USE_TLS=true`)
- **Authentication**: Anonymous
- **Data Format**: JSON (1-second publishing interval)
- **Allowed MQTT Subscription**: `group02/#` (strictly isolated to Group 2)
- **Simulated Devices (3)**:
  - `group02/parking/zone01` (`device_id`: `zone01`)
  - `group02/parking/zone02` (`device_id`: `zone02`)
  - `group02/parking/zone03` (`device_id`: `zone03`)

## Shared Metadata Fields (5)

| Field | Type | Description |
|---|---|---|
| `device_id` | string | Zone identifier (`zone01`, `zone02`, `zone03`) |
| `timestamp` | string (ISO-8601) | UTC generation timestamp |
| `run_id` | string | Unique simulator run identifier |
| `sequence` | integer | Monotonic per-run message sequence number |
| `synthetic` | boolean | `true` — indicates synthetic educational data |

Deduplication key in memory and MySQL: **`(topic, run_id, sequence_number)`**.

## Domain Telemetry Fields (12 per Device)

| # | Field | Type | Unit | Constraints / Range |
|---|---|---|---|---|
| 1 | `capacity` | int | spaces | `1..10000` |
| 2 | `occupied_spaces` | int | spaces | `0..capacity` |
| 3 | `free_spaces` | int | spaces | `0..10000` |
| 4 | `occupancy_percent` | float | `%` | `0.0..100.0` |
| 5 | `entries_total` | int | vehicles | `>= 0` (cumulative) |
| 6 | `exits_total` | int | vehicles | `>= 0` (cumulative) |
| 7 | `vehicle_distance_cm` | float | `cm` | `0.0..1000.0` |
| 8 | `average_dwell_minutes` | float | `min` | `0.0..10000.0` |
| 9 | `gate_open` | bool | — | `true` / `false` |
| 10 | `sensor_battery_percent` | float | `%` | `0.0..100.0` |
| 11 | `ambient_light_lux` | float | `lux` | `0.0..200000.0` |
| 12 | `queue_length` | int | vehicles | `0..500` |

## Configurable Alert Thresholds (Environment Variables)

| Variable | Default | Triggered Event | Severity |
|---|---|---|---|
| `NEARLY_FULL_PCT` | `85.0` | `NEARLY_FULL` | WARNING |
| `CRITICAL_FULL_PCT` | `95.0` | `CRITICAL_FULL` | CRITICAL |
| `EXCESSIVE_QUEUE_VEHICLES` | `8` | `EXCESSIVE_QUEUE` | WARNING |
| `MAX_DWELL_MINUTES` | `90.0` | `LONG_DWELL` | WARNING |
| `gate_open == false` & queue >= limit | — | `GATE_BLOCKED` | CRITICAL |
| `MIN_SENSOR_BATTERY_PCT` | `25.0` | `LOW_SENSOR_BATTERY` | WARNING |
| `STALE_AFTER_SECONDS` | `10.0` | Zone badge transitions `online -> stale` | — |
