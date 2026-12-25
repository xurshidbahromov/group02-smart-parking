"""Offline Pytest tests for Group 2 Smart Parking analytics & alert rules.

Author: Rustamov Azizbek & Barkamol Olimov
"""

from __future__ import annotations

from tests.conftest import make_payload_bytes


def test_overall_occupancy_and_cumulative_entry_exit_changes(parking_app, processor):
    """Test 6: Computes overall occupancy across 3 zones and cumulative entry/exit deltas."""
    processor.handle_raw_message(
        "group02/parking/zone01",
        make_payload_bytes(device_id="zone01", seq=1, capacity=50, occupied=25, entries_total=100, exits_total=80),
    )
    processor.handle_raw_message(
        "group02/parking/zone01",
        make_payload_bytes(device_id="zone01", seq=2, capacity=50, occupied=35, entries_total=112, exits_total=82),
    )
    processor.handle_raw_message(
        "group02/parking/zone02",
        make_payload_bytes(device_id="zone02", seq=1, capacity=100, occupied=65, entries_total=200, exits_total=140),
    )

    state = parking_app.extensions["parking"]["state"]
    analytics = parking_app.extensions["parking"]["analytics"]
    summary = analytics.compute_overall_summary(state.get_zones_snapshot())

    assert summary["total_capacity"] == 150
    assert summary["total_occupied"] == 100
    assert summary["total_free"] == 50
    assert summary["overall_occupancy_pct"] == 66.67
    assert summary["period_entry_change"] == 12
    assert summary["period_exit_change"] == 2
    assert summary["net_vehicle_flow"] == 10
    assert summary["busiest_zone"] == "zone01"


def test_nearly_full_and_excessive_queue_alerts(parking_app, processor):
    """Test 7: Triggers NEARLY_FULL and EXCESSIVE_QUEUE warnings on threshold breach."""
    res = processor.handle_raw_message(
        "group02/parking/zone02",
        make_payload_bytes(
            device_id="zone02",
            seq=1,
            capacity=100,
            occupied=88,
            queue_length=10,
            gate_open=True,
        ),
    )
    assert res["accepted"] is True
    assert res["events_triggered"] == 2

    events = parking_app.extensions["parking"]["state"].get_events_snapshot()
    types = {e["event_type"] for e in events}
    assert types == {"NEARLY_FULL", "EXCESSIVE_QUEUE"}


def test_critical_full_gate_blocked_and_low_battery_alerts(parking_app, processor):
    """Test 8: Triggers CRITICAL_FULL, GATE_BLOCKED, LONG_DWELL, and LOW_SENSOR_BATTERY."""
    res = processor.handle_raw_message(
        "group02/parking/zone01",
        make_payload_bytes(
            device_id="zone01",
            seq=1,
            capacity=50,
            occupied=50,
            queue_length=14,
            gate_open=False,
            average_dwell_minutes=95.0,
            sensor_battery_percent=18.5,
        ),
    )
    assert res["accepted"] is True
    assert res["events_triggered"] == 5

    events = parking_app.extensions["parking"]["state"].get_events_snapshot()
    types = {e["event_type"] for e in events}
    assert types == {
        "CRITICAL_FULL",
        "EXCESSIVE_QUEUE",
        "LONG_DWELL",
        "GATE_BLOCKED",
        "LOW_SENSOR_BATTERY",
    }


def test_normal_reading_triggers_no_alerts(parking_app, processor):
    """Test 9: Healthy normal reading triggers zero abnormal events."""
    res = processor.handle_raw_message(
        "group02/parking/zone03",
        make_payload_bytes(
            device_id="zone03",
            seq=1,
            capacity=70,
            occupied=35,
            queue_length=1,
            gate_open=True,
            average_dwell_minutes=30.0,
            sensor_battery_percent=85.0,
        ),
    )
    assert res["accepted"] is True
    assert res["events_triggered"] == 0
    assert parking_app.extensions["parking"]["state"].get_events_snapshot() == []
