"""Group 2 Smart Parking Analytics & Configurable Alert Engine.

Author: Barkamol Olimov (Analytics & Alerts)
Calculates:
- Overall occupancy across all three simulated parking zones.
- Cumulative entry/exit counter changes and net flow.
- Abnormal conditions (nearly full, critical full, excessive queue, long wait,
  gate fault, low sensor health) using documented configurable thresholds.
"""

from __future__ import annotations

from typing import Any

from app.config import AppConfig
from app.models import ParkingEvent, ParkingReading

class ParkingAnalytics:
    """Evaluates parking KPIs and threshold-based alert rules."""

    def __init__(self, config: AppConfig) -> None:
        self.config = config

    def evaluate_reading(self, reading: ParkingReading) -> list[ParkingEvent]:
        """Inspect a validated reading and return any triggered abnormal events."""
        events: list[ParkingEvent] = []
        t = reading.telemetry
        occ_pct = float(t["occupancy_pct"])
        queue_len = int(t["waiting_vehicles"])
        wait_sec = float(t["avg_wait_time_sec"])
        gate = str(t["gate_status"]).upper()
        health = float(t["sensor_health_pct"])

        # 1. Occupancy alerts (Critical vs Nearly Full)
        if occ_pct >= self.config.critical_full_pct:
            events.append(
                ParkingEvent(
                    device_id=reading.device_id,
                    topic=reading.topic,
                    event_type="CRITICAL_FULL",
                    severity="CRITICAL",
                    message=(
                        f"{reading.device_id} critically full ({occ_pct:.1f}% >= "
                        f"{self.config.critical_full_pct:.1f}%)"
                    ),
                    metric_value=occ_pct,
                    threshold_value=self.config.critical_full_pct,
                    timestamp=reading.timestamp,
                    run_id=reading.run_id,
                    sequence_number=reading.sequence_number,
                )
            )
        elif occ_pct >= self.config.nearly_full_pct:
            events.append(
                ParkingEvent(
                    device_id=reading.device_id,
                    topic=reading.topic,
                    event_type="NEARLY_FULL",
                    severity="WARNING",
                    message=(
                        f"{reading.device_id} nearly full ({occ_pct:.1f}% >= "
                        f"{self.config.nearly_full_pct:.1f}%)"
                    ),
                    metric_value=occ_pct,
                    threshold_value=self.config.nearly_full_pct,
                    timestamp=reading.timestamp,
                    run_id=reading.run_id,
                    sequence_number=reading.sequence_number,
                )
            )

        if queue_len >= self.config.excessive_queue_vehicles:
            events.append(
                ParkingEvent(
                    device_id=reading.device_id,
                    topic=reading.topic,
                    event_type="EXCESSIVE_QUEUE",
                    severity="WARNING",
                    message=(
                        f"{reading.device_id} excessive waiting queue ({queue_len} >= "
                        f"{self.config.excessive_queue_vehicles} vehicles)"
                    ),
                    metric_value=queue_len,
                    threshold_value=self.config.excessive_queue_vehicles,
                    timestamp=reading.timestamp,
                    run_id=reading.run_id,
                    sequence_number=reading.sequence_number,
                )
            )

        # 3. Long average wait time alert
        if wait_sec >= self.config.max_wait_time_sec:
            events.append(
                ParkingEvent(
                    device_id=reading.device_id,
                    topic=reading.topic,
                    event_type="LONG_WAIT",
                    severity="WARNING",
                    message=(
                        f"{reading.device_id} high average wait time "
                        f"({wait_sec:.1f}s >= {self.config.max_wait_time_sec:.1f}s)"
                    ),
                    metric_value=wait_sec,
                    threshold_value=self.config.max_wait_time_sec,
                    timestamp=reading.timestamp,
                    run_id=reading.run_id,
                    sequence_number=reading.sequence_number,
                )
            )

        if gate == "FAULT":
            events.append(
                ParkingEvent(
                    device_id=reading.device_id,
                    topic=reading.topic,
                    event_type="GATE_FAULT",
                    severity="CRITICAL",
                    message=(
                        f"{reading.device_id} gate reported FAULT state"
                    ),
                    metric_value=gate,
                    threshold_value="OPEN/CLOSED",
                    timestamp=reading.timestamp,
                    run_id=reading.run_id,
                    sequence_number=reading.sequence_number,
                )
            )

        # 5. Low sensor health alert
        if health < self.config.min_sensor_health_pct:
            events.append(
                ParkingEvent(
                    device_id=reading.device_id,
                    topic=reading.topic,
                    event_type="LOW_SENSOR_HEALTH",
                    severity="WARNING",
                    message=(
                        f"{reading.device_id} sensor health degraded "
                        f"({health:.1f}% < {self.config.min_sensor_health_pct:.1f}%)"
                    ),
                    metric_value=health,
                    threshold_value=self.config.min_sensor_health_pct,
                    timestamp=reading.timestamp,
                    run_id=reading.run_id,
                    sequence_number=reading.sequence_number,
                )
            )

        return events

    def compute_overall_summary(self, zones_snapshot: dict[str, dict[str, Any]]) -> dict[str, Any]:
        """Compute parking-wide KPIs across all active zones."""
        total_capacity = 0
        total_occupied = 0
        total_free = 0
        total_waiting = 0
        total_period_entries = 0
        total_period_exits = 0
        active_zones = 0
        stale_zones = 0
        unavailable_zones = 0
        busiest_zone: str | None = None
        busiest_pct = -1.0

        for dev_id, zone in zones_snapshot.items():
            status = zone.get("status", "unavailable")
            if status == "online":
                active_zones += 1
            elif status == "stale":
                stale_zones += 1
            else:
                unavailable_zones += 1

            latest = zone.get("latest")
            if not latest:
                continue

            t = latest["telemetry"]
            total_capacity += int(t["capacity"])
            total_occupied += int(t["occupied_spaces"])
            total_free += int(t["free_spaces"])
            total_waiting += int(t["waiting_vehicles"])
            total_period_entries += int(zone.get("period_entry_change", 0))
            total_period_exits += int(zone.get("period_exit_change", 0))

            occ_pct = float(t["occupancy_pct"])
            if occ_pct > busiest_pct:
                busiest_pct = occ_pct
                busiest_zone = dev_id

        overall_occupancy_pct = round((total_occupied / total_capacity) * 100.0, 2) if total_capacity > 0 else 0.0

        return {
            "total_capacity": total_capacity,
            "total_occupied": total_occupied,
            "total_free": total_free,
            "overall_occupancy_pct": overall_occupancy_pct,
            "total_waiting_vehicles": total_waiting,
            "period_entry_change": total_period_entries,
            "period_exit_change": total_period_exits,
            "net_vehicle_flow": total_period_entries - total_period_exits,
            "active_zones": active_zones,
            "stale_zones": stale_zones,
            "unavailable_zones": unavailable_zones,
            "busiest_zone": busiest_zone,
            "busiest_occupancy_pct": round(busiest_pct, 2) if busiest_pct >= 0 else 0.0,
        }
