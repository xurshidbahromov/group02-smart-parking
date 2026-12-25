"""Configurable settings and alert thresholds for Group 2 Smart Parking Management.

Author: Barkamol Olimov (Analytics & Alerts)
All connection parameters and alert thresholds can be overridden via environment
variables so no credentials or site-specific secrets are hardcoded in Git.
"""

from __future__ import annotations

import os
from dataclasses import dataclass


def _env_bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None or raw == "":
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


@dataclass(frozen=True)
class AppConfig:
    # MQTT broker configuration (set via environment variables — never commit credentials!)
    mqtt_broker: str = os.environ.get("MQTT_BROKER", "127.0.0.1")
    mqtt_port: int = int(os.environ.get("MQTT_PORT", "1883"))
    mqtt_use_tls: bool = _env_bool("MQTT_USE_TLS", int(os.environ.get("MQTT_PORT", "1883")) == 8883)
    mqtt_username: str | None = os.environ.get("MQTT_USERNAME") or None
    mqtt_password: str | None = os.environ.get("MQTT_PASSWORD") or None
    mqtt_topic_prefix: str = os.environ.get("MQTT_TOPIC_PREFIX", "group02")

    # Flask web configuration
    flask_host: str = os.environ.get("FLASK_HOST", "0.0.0.0")
    flask_port: int = int(os.environ.get("FLASK_PORT", "5000"))

    # Database configuration ("mysql" or "sqlite" for isolated offline tests)
    db_backend: str = os.environ.get("DB_BACKEND", "mysql")
    mysql_host: str = os.environ.get("MYSQL_HOST", "127.0.0.1")
    mysql_port: int = int(os.environ.get("MYSQL_PORT", "3307"))
    mysql_user: str = os.environ.get("MYSQL_USER", "pythonuser")
    mysql_password: str = os.environ.get("MYSQL_PASSWORD", "")
    mysql_database: str = os.environ.get("MYSQL_DATABASE", "smart_parking_g2")
    sqlite_path: str = os.environ.get("SQLITE_PATH", ":memory:")

    # Documented configurable alert thresholds (Group 2 Smart Parking)
    nearly_full_pct: float = float(os.environ.get("NEARLY_FULL_PCT", "85.0"))
    critical_full_pct: float = float(os.environ.get("CRITICAL_FULL_PCT", "95.0"))
    excessive_queue_vehicles: int = int(os.environ.get("EXCESSIVE_QUEUE_VEHICLES", "8"))
    max_dwell_minutes: float = float(os.environ.get("MAX_DWELL_MINUTES", "90.0"))
    min_sensor_battery_pct: float = float(os.environ.get("MIN_SENSOR_BATTERY_PCT", "25.0"))
    stale_after_seconds: float = float(os.environ.get("STALE_AFTER_SECONDS", "10.0"))

    def to_public_dict(self) -> dict:
        """Return non-secret configuration for the dashboard status API."""
        return {
            "mqtt_broker": self.mqtt_broker,
            "mqtt_port": self.mqtt_port,
            "mqtt_use_tls": self.mqtt_use_tls,
            "mqtt_topic_prefix": self.mqtt_topic_prefix,
            "db_backend": self.db_backend,
            "thresholds": {
                "nearly_full_pct": self.nearly_full_pct,
                "critical_full_pct": self.critical_full_pct,
                "excessive_queue_vehicles": self.excessive_queue_vehicles,
                "max_dwell_minutes": self.max_dwell_minutes,
                "min_sensor_battery_pct": self.min_sensor_battery_pct,
                "stale_after_seconds": self.stale_after_seconds,
            },
        }


def load_config() -> AppConfig:
    """Create a fresh AppConfig reading current environment variables."""
    port = int(os.environ.get("MQTT_PORT", "1883"))
    return AppConfig(
        mqtt_broker=os.environ.get("MQTT_BROKER", "127.0.0.1"),
        mqtt_port=port,
        mqtt_use_tls=_env_bool("MQTT_USE_TLS", port == 8883),
        mqtt_username=os.environ.get("MQTT_USERNAME") or None,
        mqtt_password=os.environ.get("MQTT_PASSWORD") or None,
        mqtt_topic_prefix=os.environ.get("MQTT_TOPIC_PREFIX", "group02"),
        flask_host=os.environ.get("FLASK_HOST", "0.0.0.0"),
        flask_port=int(os.environ.get("FLASK_PORT", "5000")),
        db_backend=os.environ.get("DB_BACKEND", "mysql"),
        mysql_host=os.environ.get("MYSQL_HOST", "127.0.0.1"),
        mysql_port=int(os.environ.get("MYSQL_PORT", "3307")),
        mysql_user=os.environ.get("MYSQL_USER", "pythonuser"),
        mysql_password=os.environ.get("MYSQL_PASSWORD", ""),
        mysql_database=os.environ.get("MYSQL_DATABASE", "smart_parking_g2"),
        sqlite_path=os.environ.get("SQLITE_PATH", ":memory:"),
        nearly_full_pct=float(os.environ.get("NEARLY_FULL_PCT", "85.0")),
        critical_full_pct=float(os.environ.get("CRITICAL_FULL_PCT", "95.0")),
        excessive_queue_vehicles=int(os.environ.get("EXCESSIVE_QUEUE_VEHICLES", "8")),
        max_dwell_minutes=float(os.environ.get("MAX_DWELL_MINUTES", "90.0")),
        min_sensor_battery_pct=float(os.environ.get("MIN_SENSOR_BATTERY_PCT", "25.0")),
        stale_after_seconds=float(os.environ.get("STALE_AFTER_SECONDS", "10.0")),
    )
