"""Threshold analytics and dashboard summary calculations."""

from __future__ import annotations

from typing import Any

from app.config import AppConfig
from app.models import ParkingEvent, ParkingReading


class ParkingAnalytics:
    def __init__(self, config: AppConfig) -> None:
        self.config = config

    def evaluate_reading(self, reading: ParkingReading) -> list[ParkingEvent]:
        t = reading.telemetry
        events: list[ParkingEvent] = []

        def add(event_type: str, severity: str, message: str, value: float | str, threshold: float | str) -> None:
            events.append(ParkingEvent(
                device_id=reading.device_id,
                topic=reading.topic,
                event_type=event_type,
                severity=severity,
                message=message,
                metric_value=value,
                threshold_value=threshold,
                timestamp=reading.timestamp,
                run_id=reading.run_id,
                sequence_number=reading.sequence_number,
            ))

        occupancy = float(t["occupancy_pct"])
        if occupancy >= self.config.critical_full_pct:
            add("CRITICAL_FULL", "CRITICAL", "Zone is critically full", occupancy, self.config.critical_full_pct)
        elif occupancy >= self.config.nearly_full_pct:
            add("NEARLY_FULL", "WARNING", "Zone is nearly full", occupancy, self.config.nearly_full_pct)

        queue = int(t["waiting_vehicles"])
        if queue >= self.config.excessive_queue_vehicles:
            add("EXCESSIVE_QUEUE", "WARNING", "Waiting vehicle queue is excessive", queue, self.config.excessive_queue_vehicles)

        wait = float(t["avg_wait_time_sec"])
        if wait >= self.config.max_wait_time_sec:
            add("LONG_WAIT", "WARNING", "Average waiting time is too high", wait, self.config.max_wait_time_sec)

        if t["gate_status"] == "FAULT":
            add("GATE_FAULT", "CRITICAL", "Gate hardware reported a fault", "FAULT", "FAULT")

        health = float(t["sensor_health_pct"])
        if health < self.config.min_sensor_health_pct:
            add("LOW_SENSOR_HEALTH", "WARNING", "Sensor health is below minimum", health, self.config.min_sensor_health_pct)

        return events

    def compute_overall_summary(self, zones: dict[str, dict[str, Any]]) -> dict[str, Any]:
        total_capacity = 0
        total_occupied = 0
        total_free = 0
        total_waiting = 0
        period_entry_change = 0
        period_exit_change = 0
        active_zones = 0
        busiest_zone: str | None = None
        busiest_pct = -1.0

        for device_id, zone in zones.items():
            latest = zone.get("latest")
            if zone.get("status") == "online" and latest:
                active_zones += 1
            if latest:
                telemetry = latest["telemetry"]
                total_capacity += int(telemetry["capacity"])
                total_occupied += int(telemetry["occupied_spaces"])
                total_free += int(telemetry["free_spaces"])
                total_waiting += int(telemetry["waiting_vehicles"])
                occupancy = float(telemetry["occupancy_pct"])
                if occupancy > busiest_pct:
                    busiest_pct = occupancy
                    busiest_zone = device_id

            period_entry_change += int(zone.get("period_entry_change", 0))
            period_exit_change += int(zone.get("period_exit_change", 0))

        occupancy_pct = round((total_occupied / total_capacity * 100.0), 1) if total_capacity else 0.0
        return {
            "total_capacity": total_capacity,
            "total_occupied": total_occupied,
            "total_free": total_free,
            "total_waiting_vehicles": total_waiting,
            "overall_occupancy_pct": occupancy_pct,
            "active_zones": active_zones,
            "busiest_zone": busiest_zone,
            "busiest_occupancy_pct": round(busiest_pct, 1) if busiest_zone else 0.0,
            "period_entry_change": period_entry_change,
            "period_exit_change": period_exit_change,
            "net_vehicle_flow": period_entry_change - period_exit_change,
        }
