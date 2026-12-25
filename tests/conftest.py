"""Shared Pytest fixtures and fixed sample MQTT payloads for offline testing.

Author: Rustamov Azizbek (Pytest QA & Documentation)
All tests run completely offline using isolated in-memory SQLite and fixed JSON
payloads — zero dependency on a live MQTT broker or external MySQL server.
"""

from __future__ import annotations

import json
import pytest

from app.config import AppConfig
from app.database import ParkingDatabase
from app.web import create_app


def make_payload(
    device_id: str = "zone01",
    seq: int = 1,
    run_id: str = "run-test-001",
    capacity: int = 100,
    occupied: int = 50,
    gate_open: bool = True,
    queue_length: int = 2,
    entries_total: int = 120,
    exits_total: int = 70,
    vehicle_distance_cm: float = 120.5,
    average_dwell_minutes: float = 35.0,
    sensor_battery_percent: float = 88.0,
    ambient_light_lux: float = 320.0,
    timestamp: str = "2026-12-24T15:53:54.573+00:00",
) -> dict:
    free = max(0, capacity - occupied)
    occ_pct = round((occupied / capacity) * 100.0, 2) if capacity > 0 else 0.0
    return {
        "device_id": device_id,
        "timestamp": timestamp,
        "run_id": run_id,
        "sequence": seq,
        "synthetic": True,
        "capacity": capacity,
        "occupied_spaces": occupied,
        "free_spaces": free,
        "occupancy_percent": occ_pct,
        "entries_total": entries_total,
        "exits_total": exits_total,
        "vehicle_distance_cm": vehicle_distance_cm,
        "average_dwell_minutes": average_dwell_minutes,
        "gate_open": gate_open,
        "sensor_battery_percent": sensor_battery_percent,
        "ambient_light_lux": ambient_light_lux,
        "queue_length": queue_length,
    }


def make_payload_bytes(**kwargs) -> bytes:
    return json.dumps(make_payload(**kwargs)).encode("utf-8")


@pytest.fixture
def test_config() -> AppConfig:
    return AppConfig(
        mqtt_broker="127.0.0.1",
        mqtt_port=1883,
        mqtt_use_tls=False,
        mqtt_topic_prefix="group02",
        db_backend="sqlite",
        sqlite_path=":memory:",
        nearly_full_pct=85.0,
        critical_full_pct=95.0,
        excessive_queue_vehicles=8,
        max_dwell_minutes=90.0,
        min_sensor_battery_pct=25.0,
        stale_after_seconds=10.0,
    )


@pytest.fixture
def parking_app(test_config):
    db = ParkingDatabase(test_config)
    app = create_app(config=test_config, start_mqtt=False, db=db)
    yield app
    db.close()


@pytest.fixture
def client(parking_app):
    return parking_app.test_client()


@pytest.fixture
def processor(parking_app):
    return parking_app.extensions["parking"]["processor"]
