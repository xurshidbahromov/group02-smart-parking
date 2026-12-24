import pytest
from datetime import datetime, timedelta
from app.analytics import ParkingAnalytics
from app.config import AppConfig
from app.models import ParkingReading

@pytest.fixture
def config():
    return AppConfig(
        critical_full_pct=90.0,
        nearly_full_pct=85.0,
        excessive_queue_vehicles=8,
        max_wait_time_sec=300,
        min_sensor_health_pct=75.0,
    )

@pytest.fixture
def parking_reading(config):
    return ParkingReading(
        device_id="zone01",
        topic="group02/parking/zone01",
        timestamp=datetime.now().isoformat(),
        run_id="12345",
        sequence_number=1,
        synthetic=False,
        telemetry={
            "capacity": 100,
            "occupied_spaces": 80,
            "free_spaces": 20,
            "occupancy_pct": 80.0,
            "gate_status": "OPEN",
            "waiting_vehicles": 5,
            "entry_count": 10,
            "exit_count": 5,
            "avg_wait_time_sec": 150.0,
            "barrier_cycles": 100,
            "ambient_temp_c": 25.0,
            "sensor_health_pct": 85.0,
        },
    )

@pytest.fixture
def parking_reading_zero_capacity(config):
    return ParkingReading(
        device_id="zone01",
        topic="group02/parking/zone01",
        timestamp=datetime.now().isoformat(),
        run_id="12345",
        sequence_number=1,
        synthetic=False,
        telemetry={
            "capacity": 0,
            "occupied_spaces": 0,
            "free_spaces": 0,
            "occupancy_pct": 0.0,
            "gate_status": "OPEN",
            "waiting_vehicles": 0,
            "entry_count": 0,
            "exit_count": 0,
            "avg_wait_time_sec": 0.0,
            "barrier_cycles": 0,
            "ambient_temp_c": 25.0,
            "sensor_health_pct": 85.0,
        },
    )

@pytest.fixture
def parking_reading_queue_threshold(config):
    return ParkingReading(
        device_id="zone01",
        topic="group02/parking/zone01",
        timestamp=datetime.now().isoformat(),
        run_id="12345",
        sequence_number=1,
        synthetic=False,
        telemetry={
            "capacity": 100,
            "occupied_spaces": 80,
            "free_spaces": 20,
            "occupancy_pct": 80.0,
            "gate_status": "OPEN",
            "waiting_vehicles": 10,
            "entry_count": 10,
            "exit_count": 5,
            "avg_wait_time_sec": 150.0,
            "barrier_cycles": 100,
            "ambient_temp_c": 25.0,
            "sensor_health_pct": 85.0,
        },
    )

@pytest.fixture
def parking_reading_gate_fault(config):
    return ParkingReading(
        device_id="zone01",
        topic="group02/parking/zone01",
        timestamp=datetime.now().isoformat(),
        run_id="12345",
        sequence_number=1,
        synthetic=False,
        telemetry={
            "capacity": 100,
            "occupied_spaces": 80,
            "free_spaces": 20,
            "occupancy_pct": 80.0,
            "gate_status": "FAULT",
            "waiting_vehicles": 5,
            "entry_count": 10,
            "exit_count": 5,
            "avg_wait_time_sec": 150.0,
            "barrier_cycles": 100,
            "ambient_temp_c": 25.0,
            "sensor_health_pct": 85.0,
        },
    )

@pytest.fixture
def parking_reading_critical_full(config):
    return ParkingReading(
        device_id="zone01",
        topic="group02/parking/zone01",
        timestamp=datetime.now().isoformat(),
        run_id="12345",
        sequence_number=1,
        synthetic=False,
        telemetry={
            "capacity": 100,
            "occupied_spaces": 90,
            "free_spaces": 10,
            "occupancy_pct": 90.0,
            "gate_status": "OPEN",
            "waiting_vehicles": 5,
            "entry_count": 10,
            "exit_count": 5,
            "avg_wait_time_sec": 150.0,
            "barrier_cycles": 100,
            "ambient_temp_c": 25.0,
            "sensor_health_pct": 85.0,
        },
    )

@pytest.fixture
def parking_reading_nearly_full(config):
    return ParkingReading(
        device_id="zone01",
        topic="group02/parking/zone01",
        timestamp=datetime.now().isoformat(),
        run_id="12345",
        sequence_number=1,
        synthetic=False,
        telemetry={
            "capacity": 100,
            "occupied_spaces": 85,
            "free_spaces": 15,
            "occupancy_pct": 85.0,
            "gate_status": "OPEN",
            "waiting_vehicles": 5,
            "entry_count": 10,
            "exit_count": 5,
            "avg_wait_time_sec": 150.0,
            "barrier_cycles": 100,
            "ambient_temp_c": 25.0,
            "sensor_health_pct": 85.0,
        },
    )

@pytest.fixture
def parking_reading_overall_50(config):
    return ParkingReading(
        device_id="zone01",
        topic="group02/parking/zone01",
        timestamp=datetime.now().isoformat(),
        run_id="12345",
        sequence_number=1,
        synthetic=False,
        telemetry={
            "capacity": 100,
            "occupied_spaces": 50,
            "free_spaces": 50,
            "occupancy_pct": 50.0,
            "gate_status": "OPEN",
            "waiting_vehicles": 5,
            "entry_count": 10,
            "exit_count": 5,
            "avg_wait_time_sec": 150.0,
            "barrier_cycles": 100,
            "ambient_temp_c": 25.0,
            "sensor_health_pct": 85.0,
        },
    )

def test_queue_threshold_boundary(config, parking_reading_queue_threshold):
    analytics = ParkingAnalytics(config)
    events = analytics.evaluate_reading(parking_reading_queue_threshold)
    assert len(events) == 1
    assert events[0].event_type == "EXCESSIVE_QUEUE"
    assert events[0].severity == "WARNING"
    assert events[0].metric_value == 10
    assert events[0].threshold_value == 8

def test_gate_fault_vs_open(config, parking_reading_gate_fault):
    analytics = ParkingAnalytics(config)
    events = analytics.evaluate_reading(parking_reading_gate_fault)
    assert len(events) == 1
    assert events[0].event_type == "GATE_FAULT"
    assert events[0].severity == "CRITICAL"
    assert events[0].metric_value == "FAULT"
    assert events[0].threshold_value == "OPEN/CLOSED"

def test_critical_full(config, parking_reading_critical_full):
    analytics = ParkingAnalytics(config)
    events = analytics.evaluate_reading(parking_reading_critical_full)
    assert len(events) == 1
    assert events[0].event_type == "CRITICAL_FULL"
    assert events[0].severity == "CRITICAL"
    assert events[0].metric_value == 90.0
    assert events[0].threshold_value == 90.0

def test_nearly_full(config, parking_reading_nearly_full):
    analytics = ParkingAnalytics(config)
    events = analytics.evaluate_reading(parking_reading_nearly_full)
    assert len(events) == 1
    assert events[0].event_type == "NEARLY_FULL"
    assert events[0].severity == "WARNING"
    assert events[0].metric_value == 85.0
    assert events[0].threshold_value == 85.0

def test_overall_50(config, parking_reading_overall_50):
    analytics = ParkingAnalytics(config)
    events = analytics.evaluate_reading(parking_reading_overall_50)
    assert len(events) == 0

def test_zero_capacity(config, parking_reading_zero_capacity):
    analytics = ParkingAnalytics(config)
    events = analytics.evaluate_reading(parking_reading_zero_capacity)
    assert len(events) == 0
    assert analytics.compute_overall_summary({}) == {
        "total_capacity": 0,
        "total_occupied": 0,
        "total_free": 0,
        "overall_occupancy_pct": 0.0,
        "total_waiting_vehicles": 0,
        "period_entry_change": 0,
        "period_exit_change": 0,
        "net_vehicle_flow": 0,
        "active_zones": 0,
        "stale_zones": 0,
        "unavailable_zones": 0,
        "busiest_zone": None,
        "busiest_occupancy_pct": 0.0,
    }
