"""Historical Matplotlib visualizations for Group 2 Smart Parking Management.

Author: Abduvaliev Abdulaziz (Flask Web Dashboard & Matplotlib Plots)
Matched to the clean solid-glass dark slate palette of the web dashboard.
"""

from __future__ import annotations

import io
import threading
from collections import defaultdict
from datetime import datetime
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

_PLOT_LOCK = threading.Lock()

BG_COLOR = "#f7f9fc"
AX_COLOR = "#f7f9fc"
INK_COLOR = "#0f172a"
MUTED_COLOR = "#475569"
GRID_COLOR = "#dfe5ef"
SPINE_COLOR = "#cbd5e1"

ZONE_PALETTE = {
    "zone01": "#1d4ed8",
    "zone02": "#0f766e",
    "zone03": "#b45309",
}


def _parse_label(row: dict[str, Any], idx: int) -> str:
    raw_ts = row.get("recorded_at") or row.get("received_at") or ""
    if isinstance(raw_ts, str) and len(raw_ts) >= 19:
        try:
            dt = datetime.fromisoformat(raw_ts.replace("Z", "+00:00"))
            return dt.strftime("%H:%M:%S")
        except ValueError:
            pass
    return f"#{row.get('sequence_number', idx)}"


def _style_axis(ax) -> None:
    ax.set_facecolor(AX_COLOR)
    ax.tick_params(colors=MUTED_COLOR, labelsize=8.5, length=0)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color(SPINE_COLOR)
    ax.spines["bottom"].set_color(SPINE_COLOR)
    ax.grid(True, linestyle="-", linewidth=0.6, alpha=0.75, color=GRID_COLOR)


def _empty_chart(title: str, subtitle: str) -> bytes:
    fig, ax = plt.subplots(figsize=(8.2, 3.1), dpi=120)
    fig.patch.set_facecolor(BG_COLOR)
    ax.set_facecolor(AX_COLOR)
    ax.text(0.5, 0.5, subtitle, ha="center", va="center", color=MUTED_COLOR, fontsize=10.5, transform=ax.transAxes)
    ax.set_title(title, color=INK_COLOR, fontsize=11, fontweight="semibold", loc="left", pad=10)
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_visible(False)
    buf = io.BytesIO()
    fig.tight_layout()
    fig.savefig(buf, format="png", facecolor=BG_COLOR)
    plt.close(fig)
    return buf.getvalue()


def render_occupancy_chart(
    rows: list[dict[str, Any]],
    device_filter: str = "all",
    minutes: int | None = 60,
    nearly_full_pct: float = 85.0,
) -> bytes:
    """Visualization #1: Historical Occupancy Rate (%) by Zone over Time."""
    range_label = f"Last {minutes} min" if minutes else "All time"
    scope = "All zones" if device_filter == "all" else device_filter
    title = f"Occupancy rate (%) — {scope}, {range_label}"

    with _PLOT_LOCK:
        if not rows:
            return _empty_chart(title, "No historical occupancy readings yet.")

        grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for row in rows:
            grouped[str(row["device_id"])].append(row)

        fig, ax = plt.subplots(figsize=(8.2, 3.1), dpi=120)
        fig.patch.set_facecolor(BG_COLOR)
        _style_axis(ax)

        for dev_id, items in sorted(grouped.items()):
            xs = list(range(len(items)))
            ys = [float(r["occupancy_pct"]) for r in items]
            ax.plot(xs, ys, marker="o", markersize=2.8, linewidth=1.8, label=dev_id, color=ZONE_PALETTE.get(dev_id, "#3b82f6"))

        ax.axhline(nearly_full_pct, color="#be123c", linestyle="--", linewidth=1.1, alpha=0.85, label=f"Alert ({nearly_full_pct:.0f}%)")

        longest = max(grouped.values(), key=len)
        step = max(1, len(longest) // 6)
        tick_idx = list(range(0, len(longest), step))
        ax.set_xticks(tick_idx)
        ax.set_xticklabels([_parse_label(longest[i], i) for i in tick_idx], rotation=18, color=MUTED_COLOR, fontsize=8)

        ax.set_ylim(0, 105)
        ax.set_ylabel("Occupancy %", color=MUTED_COLOR, fontsize=8.5)
        ax.set_title(title, color=INK_COLOR, fontsize=11, fontweight="semibold", loc="left", pad=10)
        ax.legend(frameon=True, facecolor="#edf1f7", edgecolor=SPINE_COLOR, labelcolor=INK_COLOR, fontsize=8, ncol=4, loc="lower left")

        buf = io.BytesIO()
        fig.tight_layout()
        fig.savefig(buf, format="png", facecolor=BG_COLOR)
        plt.close(fig)
        return buf.getvalue()


def render_queue_and_flow_chart(
    rows: list[dict[str, Any]],
    device_filter: str = "all",
    minutes: int | None = 60,
    excessive_queue: int = 8,
) -> bytes:
    """Visualization #2: Waiting Vehicles Queue & Cumulative Entry/Exit Comparison."""
    range_label = f"Last {minutes} min" if minutes else "All time"
    scope = "All zones" if device_filter == "all" else device_filter
    title = f"Waiting queue & entry/exit flow — {scope}, {range_label}"

    with _PLOT_LOCK:
        if not rows:
            return _empty_chart(title, "No historical queue or entry/exit readings yet.")

        grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for row in rows:
            grouped[str(row["device_id"])].append(row)

        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(8.2, 3.1), dpi=120)
        fig.patch.set_facecolor(BG_COLOR)

        _style_axis(ax1)
        for dev_id, items in sorted(grouped.items()):
            xs = list(range(len(items)))
            ys = [int(r["waiting_vehicles"]) for r in items]
            ax1.plot(xs, ys, marker="o", markersize=2.5, linewidth=1.7, label=dev_id, color=ZONE_PALETTE.get(dev_id, "#3b82f6"))
        ax1.axhline(excessive_queue, color="#be123c", linestyle="--", linewidth=1.1, alpha=0.85, label=f"Limit ({excessive_queue})")
        ax1.set_title("Waiting vehicles", color=INK_COLOR, fontsize=9.8, fontweight="semibold", loc="left")
        ax1.set_ylabel("Vehicles", color=MUTED_COLOR, fontsize=8.5)
        ax1.set_xlabel("Samples", color=MUTED_COLOR, fontsize=8)
        ax1.legend(frameon=True, facecolor="#edf1f7", edgecolor=SPINE_COLOR, labelcolor=INK_COLOR, fontsize=7.5)

        _style_axis(ax2)
        devices = sorted(grouped.keys())
        entries_delta = [max(0, int(grouped[d][-1]["entry_count"]) - int(grouped[d][0]["entry_count"])) for d in devices]
        exits_delta = [max(0, int(grouped[d][-1]["exit_count"]) - int(grouped[d][0]["exit_count"])) for d in devices]

        x_pos = list(range(len(devices)))
        width = 0.34
        ax2.bar([x - width / 2 for x in x_pos], entries_delta, width=width, label="Entries", color="#1d4ed8")
        ax2.bar([x + width / 2 for x in x_pos], exits_delta, width=width, label="Exits", color="#94a3b8")
        ax2.set_xticks(x_pos)
        ax2.set_xticklabels(devices, color=MUTED_COLOR, fontsize=8.5)
        ax2.set_title(f"Entry / exit delta ({range_label})", color=INK_COLOR, fontsize=9.8, fontweight="semibold", loc="left")
        ax2.set_ylabel("Vehicles", color=MUTED_COLOR, fontsize=8.5)
        ax2.legend(frameon=True, facecolor="#edf1f7", edgecolor=SPINE_COLOR, labelcolor=INK_COLOR, fontsize=7.5)

        fig.suptitle(title, color=INK_COLOR, fontsize=10.5, fontweight="semibold", x=0.02, ha="left")
        buf = io.BytesIO()
        fig.tight_layout(rect=(0, 0, 1, 0.93))
        fig.savefig(buf, format="png", facecolor=BG_COLOR)
        plt.close(fig)
        return buf.getvalue()
