"""MySQL (production) and SQLite (isolated test) storage layer with deduplication.

Author: Xurshidbek Bahromov (Team Leader — Database & Infrastructure)
Prevents duplicate telemetry inserts using a composite UNIQUE constraint on
``(topic, run_id, sequence_number)``.
"""

from __future__ import annotations

import json
import logging
import sqlite3
import threading
from datetime import datetime, timedelta, timezone
from typing import Any

from app.config import AppConfig
from app.models import ParkingEvent, ParkingReading

logger = logging.getLogger(__name__)

try:
    import mysql.connector
    from mysql.connector import errorcode
except ImportError:  # pragma: no cover
    mysql = None
    errorcode = None


MYSQL_SCHEMA_STATEMENTS = (
    """
    CREATE TABLE IF NOT EXISTS parking_readings (
        id BIGINT AUTO_INCREMENT PRIMARY KEY,
        topic VARCHAR(120) NOT NULL,
        device_id VARCHAR(64) NOT NULL,
        run_id VARCHAR(64) NOT NULL,
        sequence_number BIGINT NOT NULL,
        synthetic BOOLEAN NOT NULL DEFAULT TRUE,
        recorded_at VARCHAR(40) NOT NULL,
        received_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
        capacity INT NOT NULL,
        occupied_spaces INT NOT NULL,
        free_spaces INT NOT NULL,
        occupancy_pct DECIMAL(6, 2) NOT NULL,
        gate_status VARCHAR(16) NOT NULL,
        waiting_vehicles INT NOT NULL,
        entry_count INT NOT NULL,
        exit_count INT NOT NULL,
        avg_wait_time_sec DECIMAL(8, 2) NOT NULL,
        telemetry_json JSON NOT NULL,
        UNIQUE KEY uq_topic_run_seq (topic, run_id, sequence_number),
        INDEX idx_device_received (device_id, received_at)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS parking_events (
        id BIGINT AUTO_INCREMENT PRIMARY KEY,
        device_id VARCHAR(64) NOT NULL,
        topic VARCHAR(120) NOT NULL,
        event_type VARCHAR(48) NOT NULL,
        severity VARCHAR(16) NOT NULL,
        message VARCHAR(255) NOT NULL,
        metric_value VARCHAR(64) NOT NULL,
        threshold_value VARCHAR(64) NOT NULL,
        recorded_at VARCHAR(40) NOT NULL,
        run_id VARCHAR(64) NOT NULL,
        sequence_number BIGINT NOT NULL,
        created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
        INDEX idx_event_device_created (device_id, created_at)
    )
    """,
)

SQLITE_SCHEMA_STATEMENTS = (
    """
    CREATE TABLE IF NOT EXISTS parking_readings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        topic TEXT NOT NULL,
        device_id TEXT NOT NULL,
        run_id TEXT NOT NULL,
        sequence_number INTEGER NOT NULL,
        synthetic INTEGER NOT NULL DEFAULT 1,
        recorded_at TEXT NOT NULL,
        received_at TEXT NOT NULL,
        capacity INTEGER NOT NULL,
        occupied_spaces INTEGER NOT NULL,
        free_spaces INTEGER NOT NULL,
        occupancy_pct REAL NOT NULL,
        gate_status TEXT NOT NULL,
        waiting_vehicles INTEGER NOT NULL,
        entry_count INTEGER NOT NULL,
        exit_count INTEGER NOT NULL,
        avg_wait_time_sec REAL NOT NULL,
        telemetry_json TEXT NOT NULL,
        UNIQUE(topic, run_id, sequence_number)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS parking_events (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        device_id TEXT NOT NULL,
        topic TEXT NOT NULL,
        event_type TEXT NOT NULL,
        severity TEXT NOT NULL,
        message TEXT NOT NULL,
        metric_value TEXT NOT NULL,
        threshold_value TEXT NOT NULL,
        recorded_at TEXT NOT NULL,
        run_id TEXT NOT NULL,
        sequence_number INTEGER NOT NULL,
        created_at TEXT NOT NULL
    )
    """,
)


class ParkingDatabase:
    """Thread-safe persistence layer supporting MySQL in prod and SQLite in tests."""

    def __init__(self, config: AppConfig) -> None:
        self.config = config
        self.backend = config.db_backend.lower()
        self._lock = threading.Lock()
        self._sqlite_conn: sqlite3.Connection | None = None
        self._mysql_conn = None
        self._initialized = False

        if self.backend == "sqlite":
            self._init_sqlite()
        else:
            # Lazily connect to MySQL so app still starts even if MySQL is temporarily down
            try:
                self._ensure_mysql()
            except Exception as exc:
                logger.warning("MySQL not immediately reachable at startup: %s", exc)

    def _init_sqlite(self) -> None:
        self._sqlite_conn = sqlite3.connect(
            self.config.sqlite_path,
            check_same_thread=False,
        )
        self._sqlite_conn.row_factory = sqlite3.Row
        cur = self._sqlite_conn.cursor()
        for stmt in SQLITE_SCHEMA_STATEMENTS:
            cur.execute(stmt)
        self._sqlite_conn.commit()
        cur.close()
        self._initialized = True

    def _ensure_mysql(self) -> None:
        if mysql is None:
            raise RuntimeError("mysql-connector-python is not installed.")
        if self._mysql_conn is not None and self._mysql_conn.is_connected():
            return
        self._mysql_conn = mysql.connector.connect(
            host=self.config.mysql_host,
            port=self.config.mysql_port,
            user=self.config.mysql_user,
            password=self.config.mysql_password,
            database=self.config.mysql_database,
            connection_timeout=5,
        )
        if not self._initialized:
            cur = self._mysql_conn.cursor()
            for stmt in MYSQL_SCHEMA_STATEMENTS:
                cur.execute(stmt)
            self._mysql_conn.commit()
            cur.close()
            self._initialized = True

    def save_reading(self, reading: ParkingReading) -> bool:
        """Persist a reading; returns True if inserted, False if duplicate or DB unavailable."""
        t = reading.telemetry
        params = (
            reading.topic,
            reading.device_id,
            reading.run_id,
            reading.sequence_number,
            1 if reading.synthetic else 0,
            reading.timestamp,
            reading.received_at,
            t["capacity"],
            t["occupied_spaces"],
            t["free_spaces"],
            t["occupancy_percent"],
            "OPEN" if t["gate_open"] else "CLOSED",
            t["queue_length"],
            t["entries_total"],
            t["exits_total"],
            t["average_dwell_minutes"],
            json.dumps(t),
        )

        with self._lock:
            if self.backend == "sqlite":
                assert self._sqlite_conn is not None
                cur = self._sqlite_conn.cursor()
                try:
                    cur.execute(
                        """
                        INSERT INTO parking_readings (
                            topic, device_id, run_id, sequence_number, synthetic,
                            recorded_at, received_at, capacity, occupied_spaces,
                            free_spaces, occupancy_pct, gate_status, waiting_vehicles,
                            entry_count, exit_count, avg_wait_time_sec, telemetry_json
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        params,
                    )
                    self._sqlite_conn.commit()
                    return True
                except sqlite3.IntegrityError:
                    return False
                finally:
                    cur.close()

            try:
                self._ensure_mysql()
                cur = self._mysql_conn.cursor()
                try:
                    cur.execute(
                        """
                        INSERT INTO parking_readings (
                            topic, device_id, run_id, sequence_number, synthetic,
                            recorded_at, capacity, occupied_spaces,
                            free_spaces, occupancy_pct, gate_status, waiting_vehicles,
                            entry_count, exit_count, avg_wait_time_sec, telemetry_json
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        """,
                        params[:6] + params[7:],
                    )
                    self._mysql_conn.commit()
                    return True
                except mysql.connector.IntegrityError:
                    self._mysql_conn.rollback()
                    return False
                finally:
                    cur.close()
            except Exception as exc:
                logger.warning("Failed to save reading to MySQL: %s", exc)
                self._mysql_conn = None
                return False

    def save_events(self, events: list[ParkingEvent]) -> int:
        if not events:
            return 0
        now_iso = datetime.now(timezone.utc).isoformat()
        with self._lock:
            if self.backend == "sqlite":
                assert self._sqlite_conn is not None
                cur = self._sqlite_conn.cursor()
                rows = [
                    (
                        e.device_id, e.topic, e.event_type, e.severity, e.message,
                        str(e.metric_value), str(e.threshold_value), e.timestamp,
                        e.run_id, e.sequence_number, now_iso,
                    )
                    for e in events
                ]
                cur.executemany(
                    """
                    INSERT INTO parking_events (
                        device_id, topic, event_type, severity, message,
                        metric_value, threshold_value, recorded_at,
                        run_id, sequence_number, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    rows,
                )
                self._sqlite_conn.commit()
                count = cur.rowcount
                cur.close()
                return count

            try:
                self._ensure_mysql()
                cur = self._mysql_conn.cursor()
                rows = [
                    (
                        e.device_id, e.topic, e.event_type, e.severity, e.message,
                        str(e.metric_value), str(e.threshold_value), e.timestamp,
                        e.run_id, e.sequence_number,
                    )
                    for e in events
                ]
                cur.executemany(
                    """
                    INSERT INTO parking_events (
                        device_id, topic, event_type, severity, message,
                        metric_value, threshold_value, recorded_at,
                        run_id, sequence_number
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    rows,
                )
                self._mysql_conn.commit()
                count = cur.rowcount
                cur.close()
                return count
            except Exception as exc:
                logger.warning("Failed to save events to MySQL: %s", exc)
                self._mysql_conn = None
                return 0

    def query_readings(
        self,
        device_id: str | None = None,
        minutes: int | None = None,
        limit: int = 500,
    ) -> list[dict[str, Any]]:
        """Retrieve historical readings filtered by device_id and time window."""
        with self._lock:
            if self.backend == "sqlite":
                assert self._sqlite_conn is not None
                clauses = []
                args: list[Any] = []
                if device_id and device_id != "all":
                    clauses.append("device_id = ?")
                    args.append(device_id)
                if minutes is not None and minutes > 0:
                    cutoff = (datetime.now(timezone.utc) - timedelta(minutes=minutes)).isoformat()
                    clauses.append("received_at >= ?")
                    args.append(cutoff)
                where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
                sql = f"""
                    SELECT topic, device_id, run_id, sequence_number, recorded_at,
                           received_at, capacity, occupied_spaces, free_spaces,
                           occupancy_pct, gate_status, waiting_vehicles,
                           entry_count, exit_count, avg_wait_time_sec, telemetry_json
                    FROM parking_readings
                    {where}
                    ORDER BY id ASC
                    LIMIT ?
                """
                args.append(limit)
                cur = self._sqlite_conn.cursor()
                rows = [dict(r) for r in cur.execute(sql, args).fetchall()]
                cur.close()
                for row in rows:
                    if isinstance(row.get("telemetry_json"), str):
                        row["telemetry"] = json.loads(row["telemetry_json"])
                return rows

            try:
                self._ensure_mysql()
                clauses = []
                args = []
                if device_id and device_id != "all":
                    clauses.append("device_id = %s")
                    args.append(device_id)
                if minutes is not None and minutes > 0:
                    clauses.append("received_at >= (UTC_TIMESTAMP() - INTERVAL %s MINUTE)")
                    args.append(minutes)
                where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
                sql = f"""
                    SELECT topic, device_id, run_id, sequence_number, recorded_at,
                           received_at, capacity, occupied_spaces, free_spaces,
                           occupancy_pct, gate_status, waiting_vehicles,
                           entry_count, exit_count, avg_wait_time_sec, telemetry_json
                    FROM parking_readings
                    {where}
                    ORDER BY id ASC
                    LIMIT %s
                """
                args.append(limit)
                cur = self._mysql_conn.cursor(dictionary=True)
                cur.execute(sql, args)
                rows = cur.fetchall()
                cur.close()
                for row in rows:
                    if isinstance(row.get("received_at"), datetime):
                        row["received_at"] = row["received_at"].isoformat()
                    for num_k in ("occupancy_pct", "avg_wait_time_sec"):
                        if row.get(num_k) is not None:
                            row[num_k] = float(row[num_k])
                    if isinstance(row.get("telemetry_json"), str):
                        row["telemetry"] = json.loads(row["telemetry_json"])
                    else:
                        row["telemetry"] = row.get("telemetry_json")
                return rows
            except Exception as exc:
                logger.warning("Failed to query readings from MySQL: %s", exc)
                self._mysql_conn = None
                return []

    def query_events(self, device_id: str | None = None, limit: int = 50) -> list[dict[str, Any]]:
        with self._lock:
            if self.backend == "sqlite":
                assert self._sqlite_conn is not None
                cur = self._sqlite_conn.cursor()
                if device_id and device_id != "all":
                    rows = cur.execute(
                        "SELECT * FROM parking_events WHERE device_id = ? ORDER BY id DESC LIMIT ?",
                        (device_id, limit),
                    ).fetchall()
                else:
                    rows = cur.execute(
                        "SELECT * FROM parking_events ORDER BY id DESC LIMIT ?",
                        (limit,),
                    ).fetchall()
                cur.close()
                return [dict(r) for r in rows]

            try:
                self._ensure_mysql()
                cur = self._mysql_conn.cursor(dictionary=True)
                if device_id and device_id != "all":
                    cur.execute(
                        "SELECT * FROM parking_events WHERE device_id = %s ORDER BY id DESC LIMIT %s",
                        (device_id, limit),
                    )
                else:
                    cur.execute(
                        "SELECT * FROM parking_events ORDER BY id DESC LIMIT %s",
                        (limit,),
                    )
                rows = cur.fetchall()
                cur.close()
                for row in rows:
                    if isinstance(row.get("created_at"), datetime):
                        row["created_at"] = row["created_at"].isoformat()
                return rows
            except Exception as exc:
                logger.warning("Failed to query events from MySQL: %s", exc)
                self._mysql_conn = None
                return []

    def close(self) -> None:
        with self._lock:
            if self._sqlite_conn is not None:
                self._sqlite_conn.close()
                self._sqlite_conn = None
            if self._mysql_conn is not None:
                try:
                    self._mysql_conn.close()
                except Exception:
                    pass
                self._mysql_conn = None
