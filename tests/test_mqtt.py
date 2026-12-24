"""Offline Pytest tests for MQTT payload processing, validation, and deduplication.

Author: Rustamov Azizbek (Pytest QA)
"""

from __future__ import annotations

import json

from tests.conftest import make_payload, make_payload_bytes


def test_valid_payload_processing_and_three_devices(parking_app, processor):
    """Test 1: Accepts valid JSON payloads and distinguishes all 3 simulated zones."""
    for idx, dev in enumerate(("zone01", "zone02", "zone03"), start=1):
        topic = f"group02/parking/{dev}"
        res = processor.handle_raw_message(
            topic,
            make_payload_bytes(device_id=dev, seq=idx, occupied=30 + idx * 10),
        )
        assert res["accepted"] is True
        assert res["device_id"] == dev

    zones = parking_app.extensions["parking"]["state"].get_zones_snapshot()
    assert set(zones.keys()) == {"zone01", "zone02", "zone03"}
    assert zones["zone01"]["latest"]["telemetry"]["occupied_spaces"] == 40
    assert zones["zone02"]["latest"]["telemetry"]["occupied_spaces"] == 50
    assert zones["zone03"]["latest"]["telemetry"]["occupied_spaces"] == 60
    assert zones["zone01"]["status"] == "online"


def test_storage_retrieval_and_duplicate_handling(parking_app, processor):
    """Test 2: Stores readings in DB and ignores duplicates by (topic, run_id, seq)."""
    topic = "group02/parking/zone01"
    raw = make_payload_bytes(device_id="zone01", run_id="run-A", seq=7, occupied=65)

    first = processor.handle_raw_message(topic, raw)
    duplicate = processor.handle_raw_message(topic, raw)

    assert first["accepted"] is True
    assert duplicate["accepted"] is False
    assert duplicate["reason"] == "duplicate"

    db = parking_app.extensions["parking"]["db"]
    rows = db.query_readings(device_id="zone01", minutes=60)
    assert len(rows) == 1
    assert rows[0]["sequence_number"] == 7
    assert rows[0]["occupied_spaces"] == 65

    status = parking_app.extensions["parking"]["state"].get_status_snapshot()
    assert status["duplicate_messages"] == 1


def test_malformed_json_and_invalid_utf8_do_not_crash(parking_app, processor):
    """Test 3: Handles broken JSON, empty payload, and invalid UTF-8 bytes safely."""
    topic = "group02/parking/zone01"

    r1 = processor.handle_raw_message(topic, b"{not valid json")
    r2 = processor.handle_raw_message(topic, b"")
    r3 = processor.handle_raw_message(topic, b"\xff\xfe\xfd")

    for res in (r1, r2, r3):
        assert res["accepted"] is False
        assert res["reason"] == "malformed_payload"

    status = parking_app.extensions["parking"]["state"].get_status_snapshot()
    assert status["malformed_messages"] == 3
    assert status["total_messages"] == 0


def test_missing_required_fields_rejected(parking_app, processor):
    """Test 4: Rejects payloads missing required metadata or telemetry fields."""
    topic = "group02/parking/zone02"

    # Missing telemetry field
    incomplete = make_payload(device_id="zone02", seq=1)
    del incomplete["waiting_vehicles"]
    r1 = processor.handle_raw_message(topic, json.dumps(incomplete))
    assert r1["accepted"] is False
    assert r1["reason"] == "malformed_payload"

    # Missing shared metadata field
    no_meta = make_payload(device_id="zone02", seq=2)
    del no_meta["run_id"]
    r2 = processor.handle_raw_message(topic, json.dumps(no_meta))
    assert r2["accepted"] is False
    assert r2["reason"] == "malformed_payload"

    # Impossible physical values: occupied > capacity
    bad_vals = make_payload(device_id="zone02", seq=3, capacity=50, occupied=80)
    r3 = processor.handle_raw_message(topic, json.dumps(bad_vals))
    assert r3["accepted"] is False
    assert r3["reason"] == "malformed_payload"


def test_unsupported_mqtt_topics_ignored(parking_app, processor):
    """Test 5: Ignores topics belonging to other groups or unknown paths."""
    raw = make_payload_bytes(device_id="zone01", seq=1)

    r1 = processor.handle_raw_message("group01/industrial/machine01", raw)
    r2 = processor.handle_raw_message("arduino/thermo", raw)
    r3 = processor.handle_raw_message("group02/unknown/extra/path", raw)

    for res in (r1, r2, r3):
        assert res["accepted"] is False
        assert res["reason"] == "unsupported_topic"

    status = parking_app.extensions["parking"]["state"].get_status_snapshot()
    assert status["unsupported_topic_messages"] == 3
    assert status["total_messages"] == 0
