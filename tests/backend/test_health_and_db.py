from __future__ import annotations

import sqlite3
from pathlib import Path
from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.database import init_db
from app.main import create_app


def test_health_endpoint_and_security_headers(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "test_kaliwebos.db"
    monkeypatch.setattr(settings, "db_path", db_file)

    app = create_app()
    with TestClient(app) as client:
        res = client.get("/api/v1/health")
        assert res.status_code == 200
        body = res.json()
        assert body["status"] == "ok"
        assert body["service"] == "KaliWebOS"
        assert body["workers_configured"] == 1
        assert res.headers["x-content-type-options"] == "nosniff"
        assert res.headers["x-frame-options"] == "DENY"


def test_sqlite_schema_and_wal_mode(tmp_path: Path) -> None:
    db_file = tmp_path / "schema.db"
    init_db(db_file)

    conn = sqlite3.connect(str(db_file))
    try:
        mode = conn.execute("PRAGMA journal_mode;").fetchone()[0]
        assert mode.lower() == "wal"

        tables = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table';"
            ).fetchall()
        }
        assert {"users", "sessions", "audit_logs", "app_settings"}.issubset(tables)
    finally:
        conn.close()
