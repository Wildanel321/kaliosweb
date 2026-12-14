from __future__ import annotations

import tracemalloc

from app.modules.monitoring.service import MonitoringCollector


def test_monitoring_collector_bounded_history_and_memory() -> None:
    collector = MonitoringCollector(max_history=60)
    tracemalloc.start()
    try:
        for _ in range(150):
            collector.collect_snapshot()
        current, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    assert len(collector.history) == 60
    # Ensure repeated sampling stays well below 20 MB of Python heap allocations
    assert current < 20 * 1024 * 1024
    assert peak < 25 * 1024 * 1024
