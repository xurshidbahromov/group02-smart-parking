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
    gate_status: str = "OPEN",
    waiting_vehicles: int = 2,
    entry_count: int = 120,
    exit_count: int = 70,
    avg_wait_time_sec: float = 35.0,
    barrier_cycles: int = 190,
    ambient_temp_c: float = 20.5,
    sensor_health_pct: float = 98.0,
    timestamp: str = "2026-12-21T12:00:00Z",
) -> dict:
    free = max(0, capacity - occupied)
    occ_pct = round((occupied / capacity) * 100.0, 2) if capacity > 0 else 0.0
    return {
        "device_id": device_id,
        "timestamp": timestamp,
        "run_id": run_id,
        "sequence_number": seq,
        "synthetic": True,
        "capacity": capacity,
        "occupied_spaces": occupied,
        "free_spaces": free,
        "occupancy_pct": occ_pct,
        "gate_status": gate_status,
        "waiting_vehicles": waiting_vehicles,
        "entry_count": entry_count,
        "exit_count": exit_count,
        "avg_wait_time_sec": avg_wait_time_sec,
        "barrier_cycles": barrier_cycles,
        "ambient_temp_c": ambient_temp_c,
        "sensor_health_pct": sensor_health_pct,
    }


def make_payload_bytes(**kwargs) -> bytes:
    return json.dumps(make_payload(**kwargs)).encode("utf-8")


@pytest.fixture
def test_config() -> AppConfig:
    return AppConfig(
        mqtt_broker="127.0.0.1",
        mqtt_port=1883,
        mqtt_topic_prefix="group02",
        db_backend="sqlite",
        sqlite_path=":memory:",
        nearly_full_pct=85.0,
        critical_full_pct=95.0,
        excessive_queue_vehicles=8,
        max_wait_time_sec=300.0,
        min_sensor_health_pct=75.0,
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
