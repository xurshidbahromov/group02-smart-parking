"""Offline Pytest tests for Flask web availability, JSON APIs, and Matplotlib charts.

Author: Rustamov Azizbek (Pytest QA)
"""

from __future__ import annotations

from tests.conftest import make_payload_bytes

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def test_flask_dashboard_and_health_without_live_mqtt(client):
    """Test 10: Dashboard '/' and '/health' return HTTP 200 even with zero sensor data."""
    r_home = client.get("/")
    assert r_home.status_code == 200
    assert b"Smart Parking Management" in r_home.data

    r_health = client.get("/health")
    assert r_health.status_code == 200
    body = r_health.get_json()
    assert body["status"] == "ok"
    assert body["service"] == "group02-smart-parking"


def test_api_zones_and_status_json_responses(client, processor):
    """Test 11: /api/zones and /api/status return structured JSON with 12 telemetry fields."""
    processor.handle_raw_message(
        "group02/parking/zone01",
        make_payload_bytes(device_id="zone01", seq=1, capacity=100, occupied=90, waiting_vehicles=9),
    )

    r_zones = client.get("/api/zones")
    assert r_zones.status_code == 200
    data = r_zones.get_json()
    assert "summary" in data and "zones" in data and "thresholds" in data
    assert data["summary"]["overall_occupancy_pct"] == 90.0
    assert len(data["zones"]["zone01"]["latest"]["telemetry"]) == 12

    r_status = client.get("/api/status")
    assert r_status.status_code == 200
    status_data = r_status.get_json()
    assert status_data["total_messages"] == 1
    assert len(status_data["telemetry_schema"]) == 12


def test_api_events_returns_recorded_alerts(client, processor):
    """Test 12: /api/events returns abnormal alert history filtered by device."""
    processor.handle_raw_message(
        "group02/parking/zone01",
        make_payload_bytes(device_id="zone01", seq=1, capacity=100, occupied=90, waiting_vehicles=10),
    )
    processor.handle_raw_message(
        "group02/parking/zone02",
        make_payload_bytes(device_id="zone02", seq=1, capacity=100, occupied=40, gate_status="FAULT"),
    )

    r_all = client.get("/api/events")
    assert r_all.status_code == 200
    assert r_all.get_json()["count"] >= 3

    r_z2 = client.get("/api/events?device=zone02")
    assert r_z2.status_code == 200
    z2_events = r_z2.get_json()["events"]
    assert len(z2_events) == 1
    assert z2_events[0]["event_type"] == "GATE_FAULT"


def test_matplotlib_historical_plots_empty_and_populated(client, processor):
    """Test 13: Both Matplotlib PNG endpoints work when empty and with filtered readings."""
    # Empty database must still render valid PNGs cleanly
    for url in ("/api/plots/occupancy.png", "/api/plots/queue_flow.png"):
        resp = client.get(url)
        assert resp.status_code == 200
        assert resp.mimetype == "image/png"
        assert resp.data.startswith(PNG_SIGNATURE)

    # Populate readings and query with device + time-range parameters
    for seq in range(1, 5):
        processor.handle_raw_message(
            "group02/parking/zone01",
            make_payload_bytes(
                device_id="zone01",
                seq=seq,
                occupied=50 + seq * 5,
                waiting_vehicles=seq * 2,
                entry_count=100 + seq * 3,
                exit_count=60 + seq,
            ),
        )

    for url in (
        "/api/plots/occupancy.png?device=zone01&minutes=15",
        "/api/plots/queue_flow.png?device=all&minutes=all",
    ):
        resp = client.get(url)
        assert resp.status_code == 200
        assert resp.mimetype == "image/png"
        assert resp.data.startswith(PNG_SIGNATURE)
        assert len(resp.data) > 1000
