"""Thread-safe Paho-MQTT client & message processor for Group 2 Smart Parking.

Author: Xurshidbek Bahromov (Team Leader — MQTT & Integration)
Subscribes ONLY to ``group02/#`` (or configured prefix), validates incoming JSON
against the Group 2 Data Dictionary, computes alerts, stores deduplicated rows
in MySQL/SQLite, and recovers automatically from temporary disconnects.
"""

from __future__ import annotations

import json
import logging
import os
import ssl
from typing import Any

import paho.mqtt.client as mqtt

from app.analytics import ParkingAnalytics
from app.config import AppConfig
from app.database import ParkingDatabase
from app.models import ParkingReading, ParkingState
from app.schema import is_supported_topic, validate_parking_payload

logger = logging.getLogger(__name__)


class SmartParkingProcessor:
    """Testable message pipeline decoupled from the live network MQTT broker."""

    def __init__(
        self,
        config: AppConfig,
        state: ParkingState,
        analytics: ParkingAnalytics,
        db: ParkingDatabase | None = None,
    ) -> None:
        self.config = config
        self.state = state
        self.analytics = analytics
        self.db = db

    def handle_raw_message(self, topic: str, raw_payload: bytes | str) -> dict[str, Any]:
        """Validate, deduplicate, analyze, and persist a single MQTT message.

        Never raises unhandled exceptions on malformed messages or bad topics.
        """
        if not is_supported_topic(topic, prefix=self.config.mqtt_topic_prefix):
            self.state.record_unsupported_topic(topic)
            logger.warning("Ignoring unsupported MQTT topic: %s", topic)
            return {"accepted": False, "reason": "unsupported_topic"}

        try:
            if isinstance(raw_payload, bytes):
                text = raw_payload.decode("utf-8").strip()
            elif isinstance(raw_payload, str):
                text = raw_payload.strip()
            else:
                raise ValueError("Payload must be bytes or str.")

            if not text:
                raise ValueError("Payload is empty.")

            parsed = json.loads(text)
            metadata, telemetry = validate_parking_payload(topic, parsed)
        except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
            reason = f"{topic}: {exc}"
            self.state.record_malformed(reason)
            logger.warning("Malformed MQTT payload: %s", reason)
            return {"accepted": False, "reason": "malformed_payload", "error": str(exc)}

        reading = ParkingReading(
            topic=metadata["topic"],
            device_id=metadata["device_id"],
            timestamp=metadata["timestamp"],
            run_id=metadata["run_id"],
            sequence_number=metadata["sequence_number"],
            synthetic=metadata["synthetic"],
            telemetry=telemetry,
        )

        # Evaluate abnormal conditions before storing
        events = self.analytics.evaluate_reading(reading)

        # In-memory deduplication by (topic, run_id, sequence_number)
        inserted_mem = self.state.record_reading(reading, events=events)
        if not inserted_mem:
            return {"accepted": False, "reason": "duplicate"}

        # Persistent deduplicated DB storage
        if self.db is not None:
            inserted_db = self.db.save_reading(reading)
            if inserted_db and events:
                self.db.save_events(events)

        return {
            "accepted": True,
            "device_id": reading.device_id,
            "events_triggered": len(events),
        }


class SmartParkingMQTTClient:
    """Background Paho-MQTT v2 subscriber with reconnect and optional auth."""

    def __init__(self, config: AppConfig, processor: SmartParkingProcessor) -> None:
        self.config = config
        self.processor = processor
        self._started = False

        self._client = mqtt.Client(
            callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
            client_id=f"group02-smart-parking-{os.getpid()}",
        )
        if config.mqtt_use_tls:
            self._client.tls_set(cert_reqs=ssl.CERT_REQUIRED)
        if config.mqtt_username:
            self._client.username_pw_set(config.mqtt_username, config.mqtt_password)

        self._client.reconnect_delay_set(min_delay=1, max_delay=5)
        self._client.on_connect = self._on_connect
        self._client.on_connect_fail = self._on_connect_fail
        self._client.on_disconnect = self._on_disconnect
        self._client.on_message = self._on_message

    @property
    def subscription_topic(self) -> str:
        return f"{self.config.mqtt_topic_prefix}/#"

    def _on_connect(self, client, userdata, flags, reason_code, properties) -> None:
        if not reason_code.is_failure:
            self.processor.state.set_connection_status("connected")
            client.subscribe(self.subscription_topic, qos=1)
            logger.info(
                "Connected to MQTT broker %s:%s; subscribed to %s",
                self.config.mqtt_broker,
                self.config.mqtt_port,
                self.subscription_topic,
            )
        else:
            self.processor.state.set_connection_status(
                "disconnected", f"Connection refused: {reason_code}"
            )

    def _on_connect_fail(self, client, userdata) -> None:
        msg = (
            f"Unable to reach MQTT broker {self.config.mqtt_broker}:{self.config.mqtt_port}; "
            "retrying..."
        )
        self.processor.state.set_connection_status("reconnecting", msg)
        logger.warning(msg)

    def _on_disconnect(
        self, client, userdata, disconnect_flags, reason_code, properties
    ) -> None:
        if not reason_code.is_failure:
            self.processor.state.set_connection_status("disconnected")
        else:
            self.processor.state.set_connection_status(
                "reconnecting",
                f"Disconnected unexpectedly ({reason_code}); reconnecting...",
            )

    def _on_message(self, client, userdata, message) -> None:
        self.processor.handle_raw_message(message.topic, message.payload)

    def start(self) -> None:
        if self._started:
            return
        self._started = True
        self.processor.state.set_connection_status("connecting")
        try:
            self._client.connect_async(
                self.config.mqtt_broker,
                self.config.mqtt_port,
                keepalive=60,
            )
            self._client.loop_start()
        except Exception as exc:
            self.processor.state.set_connection_status("reconnecting", str(exc))
            logger.warning("MQTT async connect failed: %s", exc)

    def stop(self) -> None:
        if not self._started:
            return
        self._started = False
        try:
            self._client.loop_stop()
            self._client.disconnect()
        except Exception:
            pass
        self.processor.state.set_connection_status("disconnected")
