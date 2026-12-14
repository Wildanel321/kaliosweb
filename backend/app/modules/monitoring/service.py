from __future__ import annotations

from collections import deque
from datetime import datetime, timezone
import os
from pathlib import Path
import platform
import time
from typing import Any, Deque

import psutil

from app.core.config import settings
from app.modules.settings.service import get_runtime_settings


class MonitoringCollector:
    """Collects bounded host telemetry via psutil with O(1) memory footprint."""

    def __init__(self, max_history: int = 60) -> None:
        self.history: Deque[dict[str, Any]] = deque(maxlen=max_history)
        self._last_net: tuple[float, int, int] | None = None
        # Prime cpu_percent so subsequent readings do not return 0.0
        psutil.cpu_percent(interval=None)

    def collect_snapshot(self) -> dict[str, Any]:
        now_mono = time.monotonic()
        now_iso = datetime.now(timezone.utc).isoformat()
        runtime_cfg = get_runtime_settings(settings.resolved_db_path())

        cpu_total = round(psutil.cpu_percent(interval=None), 1)
        cpu_per_core = [round(v, 1) for v in psutil.cpu_percent(interval=None, percpu=True)]
        load_avg = list(os.getloadavg()) if hasattr(os, "getloadavg") else None

        vm = psutil.virtual_memory()
        swap = psutil.swap_memory()

        root_path = "C:\\" if os.name == "nt" else "/"
        root_disk = psutil.disk_usage(root_path)

        partitions: list[dict[str, Any]] = []
        for part in psutil.disk_partitions(all=False):
            if "cdrom" in part.opts or part.fstype == "":
                continue
            try:
                usage = psutil.disk_usage(part.mountpoint)
                partitions.append({
                    "device": part.device,
                    "mountpoint": part.mountpoint,
                    "fstype": part.fstype,
                    "total_bytes": usage.total,
                    "used_bytes": usage.used,
                    "free_bytes": usage.free,
                    "percent": round(usage.percent, 1),
                })
            except PermissionError:
                continue

        net = psutil.net_io_counters()
        rx_rate = 0.0
        tx_rate = 0.0
        if self._last_net is not None:
            prev_t, prev_rx, prev_tx = self._last_net
            dt = max(0.1, now_mono - prev_t)
            rx_rate = max(0.0, (net.bytes_recv - prev_rx) / dt)
            tx_rate = max(0.0, (net.bytes_sent - prev_tx) / dt)
        self._last_net = (now_mono, net.bytes_recv, net.bytes_sent)

        boot_time = psutil.boot_time()
        uptime_seconds = max(0, int(time.time() - boot_time))

        warnings: list[dict[str, str]] = []
        if cpu_total >= runtime_cfg.cpu_warning_percent:
            warnings.append({
                "resource": "cpu",
                "level": "warning",
                "message": f"CPU usage at {cpu_total}% (threshold {runtime_cfg.cpu_warning_percent}%).",
            })
        if vm.percent >= runtime_cfg.ram_warning_percent:
            warnings.append({
                "resource": "memory",
                "level": "critical" if vm.percent >= 95.0 else "warning",
                "message": f"Memory usage at {round(vm.percent, 1)}% (threshold {runtime_cfg.ram_warning_percent}%).",
            })
        if root_disk.percent >= runtime_cfg.disk_warning_percent:
            warnings.append({
                "resource": "disk",
                "level": "critical" if root_disk.percent >= 95.0 else "warning",
                "message": f"Root disk usage at {round(root_disk.percent, 1)}% (threshold {runtime_cfg.disk_warning_percent}%).",
            })

        snapshot = {
            "timestamp": now_iso,
            "interval_seconds": runtime_cfg.monitoring_interval_seconds,
            "host": {
                "hostname": platform.node(),
                "os": f"{platform.system()} {platform.release()}",
                "arch": platform.machine(),
                "uptime_seconds": uptime_seconds,
            },
            "cpu": {
                "percent": cpu_total,
                "cores_logical": psutil.cpu_count(logical=True) or 1,
                "cores_physical": psutil.cpu_count(logical=False) or 1,
                "per_core": cpu_per_core,
                "load_avg": [round(x, 2) for x in load_avg] if load_avg else None,
            },
            "memory": {
                "total_bytes": vm.total,
                "used_bytes": vm.used,
                "available_bytes": vm.available,
                "percent": round(vm.percent, 1),
                "swap_total_bytes": swap.total,
                "swap_used_bytes": swap.used,
                "swap_percent": round(swap.percent, 1),
            },
            "disk": {
                "root_total_bytes": root_disk.total,
                "root_used_bytes": root_disk.used,
                "root_free_bytes": root_disk.free,
                "root_percent": round(root_disk.percent, 1),
                "partitions": partitions[:8],
            },
            "network": {
                "bytes_sent": net.bytes_sent,
                "bytes_recv": net.bytes_recv,
                "rx_bytes_per_sec": round(rx_rate, 1),
                "tx_bytes_per_sec": round(tx_rate, 1),
            },
            "warnings": warnings,
        }

        self.history.append({
            "timestamp": now_iso,
            "cpu_percent": cpu_total,
            "memory_percent": round(vm.percent, 1),
            "rx_bytes_per_sec": round(rx_rate, 1),
            "tx_bytes_per_sec": round(tx_rate, 1),
        })
        return snapshot


collector = MonitoringCollector()
