"""Group 2 (Smart Parking Management) MQTT Data Dictionary & Schema Validation.

Centralizing all topic names, metadata keys, and the 12 telemetry field
definitions here ensures that any update from the official MQTT Project Data
Dictionary only needs to be edited in this single module.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

GROUP_PREFIX = "group02"
SUBSCRIPTION_TOPIC = f"{GROUP_PREFIX}/#"

DEVICE_TOPICS: dict[str, str] = {
    "zone01": f"{GROUP_PREFIX}/parking/zone01",
    "zone02": f"{GROUP_PREFIX}/parking/zone02",
    "zone03": f"{GROUP_PREFIX}/parking/zone03",
}

TOPIC_TO_DEVICE: dict[str, str] = {topic: dev for dev, topic in DEVICE_TOPICS.items()}

# 5 required shared metadata fields from the official MQTT Data Dictionary
REQUIRED_METADATA_FIELDS: tuple[str, ...] = (
    "device_id",
    "timestamp",
    "run_id",
    "sequence",
    "synthetic",
)


@dataclass(frozen=True)
class FieldSpec:
    key: str
    label: str
    unit: str
    field_type: str  # "int", "float", "str", "bool"
    min_value: float | None = None
    max_value: float | None = None
    allowed_values: tuple[str, ...] | None = None


# 12 Smart Parking telemetry fields matching mqtt.digi2t.uz:8883 (group02/parking/zone01..03)
TELEMETRY_FIELDS: tuple[FieldSpec, ...] = (
    FieldSpec("capacity", "Total Capacity", "spaces", "int", min_value=1, max_value=10000),
    FieldSpec("occupied_spaces", "Occupied Spaces", "spaces", "int", min_value=0, max_value=10000),
    FieldSpec("free_spaces", "Free Spaces", "spaces", "int", min_value=0, max_value=10000),
    FieldSpec("occupancy_percent", "Occupancy Rate", "%", "float", min_value=0.0, max_value=100.0),
    FieldSpec("entries_total", "Cumulative Entries", "vehicles", "int", min_value=0),
    FieldSpec("exits_total", "Cumulative Exits", "vehicles", "int", min_value=0),
    FieldSpec("vehicle_distance_cm", "Vehicle Distance", "cm", "float", min_value=0.0, max_value=1000.0),
    FieldSpec("average_dwell_minutes", "Avg Dwell Time", "min", "float", min_value=0.0, max_value=10000.0),
    FieldSpec("gate_open", "Gate Open", "", "bool"),
    FieldSpec("sensor_battery_percent", "Sensor Battery", "%", "float", min_value=0.0, max_value=100.0),
    FieldSpec("ambient_light_lux", "Ambient Light", "lux", "float", min_value=0.0, max_value=200000.0),
    FieldSpec("queue_length", "Queue Length", "vehicles", "int", min_value=0, max_value=500),
)

TELEMETRY_FIELD_MAP: dict[str, FieldSpec] = {f.key: f for f in TELEMETRY_FIELDS}
REQUIRED_TELEMETRY_KEYS: tuple[str, ...] = tuple(f.key for f in TELEMETRY_FIELDS)

def is_supported_topic(topic: str, prefix: str = GROUP_PREFIX) -> bool:
    """Return True only for Group 2 parking device topics (e.g. group02/parking/zone01)."""
    if not isinstance(topic, str) or not topic.startswith(f"{prefix}/"):
        return False
    if topic in TOPIC_TO_DEVICE:
        return True
    parts = topic.split("/")
    return len(parts) == 3 and parts[0] == prefix and parts[1] == "parking" and bool(parts[2])


def extract_device_id(topic: str, payload: dict[str, Any] | None = None) -> str:
    """Resolve canonical device_id from topic or payload metadata."""
    if payload and isinstance(payload.get("device_id"), str) and payload["device_id"].strip():
        return payload["device_id"].strip()
    if topic in TOPIC_TO_DEVICE:
        return TOPIC_TO_DEVICE[topic]
    return topic.rsplit("/", 1)[-1]


def _coerce_and_validate_field(spec: FieldSpec, raw_val: Any) -> Any:
    if raw_val is None:
        raise ValueError(f"Telemetry field '{spec.key}' cannot be null.")

    if spec.field_type == "int":
        if isinstance(raw_val, bool) or not isinstance(raw_val, (int, float)):
            raise ValueError(f"Field '{spec.key}' must be an integer, got {type(raw_val).__name__}.")
        if isinstance(raw_val, float) and not raw_val.is_integer():
            raise ValueError(f"Field '{spec.key}' must be a whole integer, got {raw_val}.")
        val = int(raw_val)
    elif spec.field_type == "float":
        if isinstance(raw_val, bool) or not isinstance(raw_val, (int, float)):
            raise ValueError(f"Field '{spec.key}' must be numeric, got {type(raw_val).__name__}.")
        val = round(float(raw_val), 2)
    elif spec.field_type == "bool":
        if not isinstance(raw_val, bool):
            raise ValueError(f"Field '{spec.key}' must be a boolean, got {type(raw_val).__name__}.")
        return raw_val
    elif spec.field_type == "str":
        if not isinstance(raw_val, str) or not raw_val.strip():
            raise ValueError(f"Field '{spec.key}' must be a non-empty string.")
        val = raw_val.strip().upper() if spec.allowed_values else raw_val.strip()
        if spec.allowed_values and val not in spec.allowed_values:
            raise ValueError(
                f"Field '{spec.key}' value '{val}' not in allowed {spec.allowed_values}."
            )
        return val
    else:
        val = raw_val

    if spec.min_value is not None and val < spec.min_value:
        raise ValueError(f"Field '{spec.key}'={val} is below minimum {spec.min_value}.")
    if spec.max_value is not None and val > spec.max_value:
        raise ValueError(f"Field '{spec.key}'={val} exceeds maximum {spec.max_value}.")
    return val


def validate_parking_payload(topic: str, payload: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """Validate shared metadata and all 12 telemetry fields.

    Supports both flat JSON payloads (metadata + 12 fields at root) and nested
    payloads where telemetry fields live under a ``telemetry`` dict.
    Returns ``(metadata, telemetry)`` or raises ``ValueError``.
    """
    if not isinstance(payload, dict) or not payload:
        raise ValueError("Payload must be a non-empty JSON object.")

    # Validate shared metadata (accept official "sequence" or alias "sequence_number")
    seq_key = "sequence" if "sequence" in payload else ("sequence_number" if "sequence_number" in payload else None)
    missing_meta = [
        k for k in REQUIRED_METADATA_FIELDS
        if (k != "sequence" and k not in payload) or (k == "sequence" and seq_key is None)
    ]
    if missing_meta:
        raise ValueError(f"Missing required metadata fields: {', '.join(missing_meta)}")

    device_id = payload["device_id"]
    if not isinstance(device_id, str) or not device_id.strip():
        raise ValueError("Metadata 'device_id' must be a non-empty string.")

    timestamp = payload["timestamp"]
    if not isinstance(timestamp, str) or not timestamp.strip():
        raise ValueError("Metadata 'timestamp' must be a non-empty ISO string.")

    run_id = payload["run_id"]
    if not isinstance(run_id, str) or not run_id.strip():
        raise ValueError("Metadata 'run_id' must be a non-empty string.")

    seq = payload[seq_key]
    if isinstance(seq, bool) or not isinstance(seq, int) or seq < 0:
        raise ValueError("Metadata 'sequence' must be a non-negative integer.")

    synthetic = payload["synthetic"]
    if not isinstance(synthetic, bool):
        raise ValueError("Metadata 'synthetic' must be a boolean.")

    metadata = {
        "topic": topic,
        "device_id": device_id.strip(),
        "timestamp": timestamp.strip(),
        "run_id": run_id.strip(),
        "sequence_number": seq,
        "synthetic": synthetic,
    }

    # Support either nested "telemetry" dict or flat root keys
    source = payload["telemetry"] if isinstance(payload.get("telemetry"), dict) else payload

    missing_telemetry = [k for k in REQUIRED_TELEMETRY_KEYS if k not in source]
    if missing_telemetry:
        raise ValueError(f"Missing required telemetry fields: {', '.join(missing_telemetry)}")

    telemetry: dict[str, Any] = {}
    for spec in TELEMETRY_FIELDS:
        telemetry[spec.key] = _coerce_and_validate_field(spec, source[spec.key])

    # Application-level consistency check: occupied cannot exceed capacity
    if telemetry["occupied_spaces"] > telemetry["capacity"]:
        raise ValueError(
            f"occupied_spaces ({telemetry['occupied_spaces']}) cannot exceed capacity ({telemetry['capacity']})."
        )

    return metadata, telemetry
