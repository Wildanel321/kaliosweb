from __future__ import annotations

import json
from pathlib import Path

from app.core.config import settings
from app.core.database import get_db_connection
from app.modules.settings.schemas import RuntimeSettingsOut, RuntimeSettingsUpdate


def get_runtime_settings(db_path: Path) -> RuntimeSettingsOut:
    defaults = RuntimeSettingsOut(
        monitoring_interval_seconds=settings.monitoring_interval_seconds,
        max_terminal_sessions=settings.max_terminal_sessions,
        max_upload_mb=max(1, settings.max_upload_bytes // (1024 * 1024)),
        docker_enabled=settings.docker_enabled_by_default,
        allowed_file_roots=list(settings.allowed_file_roots),
        cpu_warning_percent=settings.cpu_warning_percent,
        ram_warning_percent=settings.ram_warning_percent,
        disk_warning_percent=settings.disk_warning_percent,
    )
    with get_db_connection(db_path) as conn:
        rows = conn.execute("SELECT key, value FROM app_settings").fetchall()
    stored = {row["key"]: row["value"] for row in rows}
    if not stored:
        return defaults

    data = defaults.model_dump()
    for key in data:
        if key in stored:
            try:
                data[key] = json.loads(stored[key])
            except json.JSONDecodeError:
                pass
    return RuntimeSettingsOut(**data)


def save_runtime_settings(db_path: Path, payload: RuntimeSettingsUpdate) -> RuntimeSettingsOut:
    items = payload.model_dump()
    with get_db_connection(db_path) as conn:
        for key, value in items.items():
            conn.execute(
                """
                INSERT INTO app_settings (key, value, updated_at)
                VALUES (?, ?, datetime('now'))
                ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                """,
                (key, json.dumps(value)),
            )
    return RuntimeSettingsOut(**items)
