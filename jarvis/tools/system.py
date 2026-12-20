"""PC health tools: CPU, memory, disk, battery, uptime and busiest programs."""

from __future__ import annotations

import json
import platform
import time
from datetime import timedelta

import psutil
from anthropic import beta_tool


def _gb(n: float) -> float:
    return round(n / 1024**3, 1)


def collect_system_stats() -> dict:
    vm = psutil.virtual_memory()
    stats: dict = {
        "computer": platform.node(),
        "os": f"{platform.system()} {platform.release()}",
        "cpu_percent": psutil.cpu_percent(interval=0.5),
        "cpu_cores": psutil.cpu_count(logical=True),
        "memory": {"used_gb": _gb(vm.used), "total_gb": _gb(vm.total), "percent": vm.percent},
        "uptime": str(timedelta(seconds=int(time.time() - psutil.boot_time()))),
        "disks": [],
    }
    for part in psutil.disk_partitions(all=False):
        try:
            du = psutil.disk_usage(part.mountpoint)
        except (PermissionError, OSError):
            continue
        stats["disks"].append(
            {"drive": part.mountpoint, "free_gb": _gb(du.free), "total_gb": _gb(du.total), "percent_used": du.percent}
        )
    battery = psutil.sensors_battery() if hasattr(psutil, "sensors_battery") else None
    if battery is not None:
        stats["battery"] = {
            "percent": round(battery.percent),
            "plugged_in": battery.power_plugged,
            "minutes_left": None if battery.secsleft in (psutil.POWER_TIME_UNLIMITED, psutil.POWER_TIME_UNKNOWN)
            else battery.secsleft // 60,
        }
    return stats


def top_processes(limit: int = 5) -> list[dict]:
    procs = []
    for p in psutil.process_iter(["name", "memory_info"]):
        try:
            mem = p.info["memory_info"]
            if mem is None:
                continue
            procs.append({"name": p.info["name"], "memory_mb": round(mem.rss / 1024**2)})
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    procs.sort(key=lambda x: x["memory_mb"], reverse=True)
    return procs[:limit]


@beta_tool
def get_system_report() -> str:
    """Check this PC's health: CPU load, memory, disk space per drive, battery, uptime,
    and the programs using the most memory. Use it for any question about the computer's state."""
    stats = collect_system_stats()
    stats["top_memory_programs"] = top_processes()
    return json.dumps(stats)
