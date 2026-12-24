"""Environment-backed configuration for the smart parking application."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def _env_float(name: str, default: float) -> float:
    return float(os.environ.get(name, str(default)))


def _env_int(name: str, default: int) -> int:
    return int(os.environ.get(name, str(default)))


@dataclass(frozen=True)
class AppConfig:
    mqtt_broker: str = "127.0.0.1"
    mqtt_port: int = 1883
    mqtt_username: str = ""
    mqtt_password: str = ""
    mqtt_topic_prefix: str = "group02"

    db_backend: str = "sqlite"
    sqlite_path: str = "smart_parking.db"
    mysql_host: str = "127.0.0.1"
    mysql_port: int = 3308
    mysql_user: str = "pythonuser"
    mysql_password: str = ""
    mysql_database: str = "smart_parking_g2"

    nearly_full_pct: float = 85.0
    critical_full_pct: float = 95.0
    excessive_queue_vehicles: int = 8
    max_wait_time_sec: float = 300.0
    min_sensor_health_pct: float = 75.0
    stale_after_seconds: float = 10.0

    flask_host: str = "0.0.0.0"
    flask_port: int = 5005

    def to_public_dict(self) -> dict:
        return {
            "mqtt_topic_prefix": self.mqtt_topic_prefix,
            "db_backend": self.db_backend,
            "thresholds": {
                "nearly_full_pct": self.nearly_full_pct,
                "critical_full_pct": self.critical_full_pct,
                "excessive_queue_vehicles": self.excessive_queue_vehicles,
                "max_wait_time_sec": self.max_wait_time_sec,
                "min_sensor_health_pct": self.min_sensor_health_pct,
                "stale_after_seconds": self.stale_after_seconds,
            },
        }


def load_config() -> AppConfig:
    project_root = Path(__file__).resolve().parent.parent
    return AppConfig(
        mqtt_broker=os.environ.get("MQTT_BROKER", "127.0.0.1"),
        mqtt_port=_env_int("MQTT_PORT", 1883),
        mqtt_username=os.environ.get("MQTT_USERNAME", ""),
        mqtt_password=os.environ.get("MQTT_PASSWORD", ""),
        mqtt_topic_prefix=os.environ.get("MQTT_TOPIC_PREFIX", "group02"),
        db_backend=os.environ.get("DB_BACKEND", "sqlite").lower(),
        sqlite_path=os.environ.get("SQLITE_PATH", str(project_root / "smart_parking.db")),
        mysql_host=os.environ.get("MYSQL_HOST", "127.0.0.1"),
        mysql_port=_env_int("MYSQL_PORT", 3308),
        mysql_user=os.environ.get("MYSQL_USER", "pythonuser"),
        mysql_password=os.environ.get("MYSQL_PASSWORD", ""),
        mysql_database=os.environ.get("MYSQL_DATABASE", "smart_parking_g2"),
        nearly_full_pct=_env_float("NEARLY_FULL_PCT", 85.0),
        critical_full_pct=_env_float("CRITICAL_FULL_PCT", 95.0),
        excessive_queue_vehicles=_env_int("EXCESSIVE_QUEUE_VEHICLES", 8),
        max_wait_time_sec=_env_float("MAX_WAIT_TIME_SEC", 300.0),
        min_sensor_health_pct=_env_float("MIN_SENSOR_HEALTH_PCT", 75.0),
        stale_after_seconds=_env_float("STALE_AFTER_SECONDS", 10.0),
        flask_host=os.environ.get("FLASK_HOST", "0.0.0.0"),
        flask_port=_env_int("FLASK_PORT", 5005),
    )
