"""Object-oriented domain models and thread-safe state store for Smart Parking.

Author: Xurshidbek Bahromov (Team Leader — Core Architecture & MQTT)
"""

from __future__ import annotations

import threading
import time
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from app.schema import DEVICE_TOPICS, TELEMETRY_FIELDS


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class ParkingReading:
    """Validated single telemetry reading from one simulated parking zone."""

    topic: str
    device_id: str
    timestamp: str
    run_id: str
    sequence_number: int
    synthetic: bool
    telemetry: dict[str, Any]
    received_at: str = field(default_factory=utc_now_iso)

    @property
    def dedup_key(self) -> tuple[str, str, int]:
        return (self.topic, self.run_id, self.sequence_number)

    def to_dict(self) -> dict[str, Any]:
        return {
            "topic": self.topic,
            "device_id": self.device_id,
            "timestamp": self.timestamp,
            "run_id": self.run_id,
            "sequence_number": self.sequence_number,
            "synthetic": self.synthetic,
            "telemetry": dict(self.telemetry),
            "received_at": self.received_at,
        }


@dataclass
class ParkingEvent:
    """Abnormal parking condition event recorded for the event history."""

    device_id: str
    topic: str
    event_type: str  # NEARLY_FULL, CRITICAL_FULL, EXCESSIVE_QUEUE, LONG_WAIT, GATE_FAULT, LOW_SENSOR_HEALTH
    severity: str    # WARNING, CRITICAL
    message: str
    metric_value: float | str
    threshold_value: float | str
    timestamp: str
    run_id: str
    sequence_number: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "device_id": self.device_id,
            "topic": self.topic,
            "event_type": self.event_type,
            "severity": self.severity,
            "message": self.message,
            "metric_value": self.metric_value,
            "threshold_value": self.threshold_value,
            "timestamp": self.timestamp,
            "run_id": self.run_id,
            "sequence_number": self.sequence_number,
        }


class ParkingZone:
    """Tracks live state, entry/exit baseline, and staleness for one zone."""

    def __init__(self, device_id: str, topic: str) -> None:
        self.device_id = device_id
        self.topic = topic
        self.latest: ParkingReading | None = None
        self.last_received_monotonic: float | None = None
        self.message_count: int = 0
        self.first_entry_count: int | None = None
        self.first_exit_count: int | None = None
        self.prev_entry_count: int | None = None
        self.prev_exit_count: int | None = None
        self.last_entry_delta: int = 0
        self.last_exit_delta: int = 0

    def update(self, reading: ParkingReading) -> None:
        entry = int(reading.telemetry["entry_count"])
        exit_c = int(reading.telemetry["exit_count"])

        if self.first_entry_count is None:
            self.first_entry_count = entry
            self.first_exit_count = exit_c
            self.last_entry_delta = 0
            self.last_exit_delta = 0
        else:
            # Handle simulator restart (counter reset) safely
            self.last_entry_delta = max(0, entry - (self.prev_entry_count or 0))
            self.last_exit_delta = max(0, exit_c - (self.prev_exit_count or 0))

        self.prev_entry_count = entry
        self.prev_exit_count = exit_c
        self.latest = reading
        self.last_received_monotonic = time.monotonic()
        self.message_count += 1

    def period_entry_change(self) -> int:
        if self.latest is None or self.first_entry_count is None:
            return 0
        return max(0, int(self.latest.telemetry["entry_count"]) - self.first_entry_count)

    def period_exit_change(self) -> int:
        if self.latest is None or self.first_exit_count is None:
            return 0
        return max(0, int(self.latest.telemetry["exit_count"]) - self.first_exit_count)

    def status(self, stale_after_seconds: float) -> str:
        if self.latest is None or self.last_received_monotonic is None:
            return "unavailable"
        age = time.monotonic() - self.last_received_monotonic
        return "stale" if age > stale_after_seconds else "online"

    def age_seconds(self) -> float | None:
        if self.last_received_monotonic is None:
            return None
        return round(max(0.0, time.monotonic() - self.last_received_monotonic), 1)

    def to_dict(self, stale_after_seconds: float) -> dict[str, Any]:
        return {
            "device_id": self.device_id,
            "topic": self.topic,
            "status": self.status(stale_after_seconds),
            "age_seconds": self.age_seconds(),
            "message_count": self.message_count,
            "period_entry_change": self.period_entry_change(),
            "period_exit_change": self.period_exit_change(),
            "last_entry_delta": self.last_entry_delta,
            "last_exit_delta": self.last_exit_delta,
            "latest": self.latest.to_dict() if self.latest else None,
        }


class ParkingState:
    """Thread-safe container holding all 3 parking zones, events, and broker metrics."""

    def __init__(self, stale_after_seconds: float = 10.0, max_events: int = 100) -> None:
        self._lock = threading.Lock()
        self.stale_after_seconds = stale_after_seconds
        self.zones: dict[str, ParkingZone] = {
            dev_id: ParkingZone(dev_id, topic) for dev_id, topic in DEVICE_TOPICS.items()
        }
        self._seen_keys: set[tuple[str, str, int]] = set()
        self._events: deque[ParkingEvent] = deque(maxlen=max_events)

        self.connection_status: str = "disconnected"
        self.last_connected_at: str | None = None
        self.last_error: str | None = None
        self.total_messages: int = 0
        self.duplicate_messages: int = 0
        self.malformed_messages: int = 0
        self.unsupported_topic_messages: int = 0

    def set_connection_status(self, status: str, error: str | None = None) -> None:
        with self._lock:
            self.connection_status = status
            if status == "connected":
                self.last_connected_at = utc_now_iso()
                self.last_error = None
            elif error is not None:
                self.last_error = error

    def record_malformed(self, reason: str) -> None:
        with self._lock:
            self.malformed_messages += 1
            self.last_error = reason

    def record_unsupported_topic(self, topic: str) -> None:
        with self._lock:
            self.unsupported_topic_messages += 1

    def record_reading(self, reading: ParkingReading, events: list[ParkingEvent] | None = None) -> bool:
        """Record a validated reading in memory; returns False if duplicate."""
        with self._lock:
            if reading.dedup_key in self._seen_keys:
                self.duplicate_messages += 1
                return False

            self._seen_keys.add(reading.dedup_key)
            if reading.device_id not in self.zones:
                self.zones[reading.device_id] = ParkingZone(reading.device_id, reading.topic)

            self.zones[reading.device_id].update(reading)
            self.total_messages += 1

            if events:
                for ev in events:
                    self._events.appendleft(ev)
            return True

    def get_zones_snapshot(self) -> dict[str, dict[str, Any]]:
        with self._lock:
            return {
                dev_id: zone.to_dict(self.stale_after_seconds)
                for dev_id, zone in self.zones.items()
            }

    def get_events_snapshot(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._lock:
            return [ev.to_dict() for ev in list(self._events)[:limit]]

    def get_status_snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "connection": self.connection_status,
                "last_connected_at": self.last_connected_at,
                "last_error": self.last_error,
                "total_messages": self.total_messages,
                "duplicate_messages": self.duplicate_messages,
                "malformed_messages": self.malformed_messages,
                "unsupported_topic_messages": self.unsupported_topic_messages,
                "telemetry_schema": [
                    {"key": f.key, "label": f.label, "unit": f.unit, "type": f.field_type}
                    for f in TELEMETRY_FIELDS
                ],
                "server_time": utc_now_iso(),
            }
