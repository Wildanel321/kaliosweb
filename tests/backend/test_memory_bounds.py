from __future__ import annotations

from pathlib import Path
import tracemalloc

from app.core.config import settings
from app.core.database import init_db
from app.modules.monitoring.service import MonitoringCollector


def test_monitoring_collector_bounded_history_and_memory(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "mem_test.db"
    init_db(db_file)
    monkeypatch.setattr(settings, "db_path", db_file)

    collector = MonitoringCollector(max_history=60)
    tracemalloc.start()
    try:
        for _ in range(150):
            collector.collect_snapshot()
        current, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    assert len(collector.history) == 60
    assert current < 20 * 1024 * 1024
    assert peak < 25 * 1024 * 1024
