from __future__ import annotations

from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.core.config import settings
from app.main import create_app


def test_monitoring_requires_auth(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(settings, "db_path", tmp_path / "mon.db")
    app = create_app()
    with TestClient(app) as client:
        assert client.get("/api/v1/monitoring/snapshot").status_code == 401
        with pytest.raises(WebSocketDisconnect):
            with client.websocket_connect("/api/v1/ws/monitoring") as ws:
                ws.receive_json()


def test_monitoring_snapshot_and_websocket(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(settings, "db_path", tmp_path / "mon2.db")
    app = create_app()
    with TestClient(app) as client:
        setup = client.post(
            "/api/v1/auth/setup",
            json={"username": "kaliadmin", "password": "StrongPass123"},
        )
        assert setup.status_code == 201
        csrf = setup.json()["csrf_token"]

        snap_res = client.get("/api/v1/monitoring/snapshot")
        assert snap_res.status_code == 200
        data = snap_res.json()
        snap = data["snapshot"]
        assert snap["cpu"]["cores_logical"] >= 1
        assert snap["memory"]["total_bytes"] > 0
        assert snap["disk"]["root_total_bytes"] > 0
        assert snap["host"]["uptime_seconds"] >= 0
        assert len(data["history"]) >= 1

        # Lower thresholds to verify warning evaluation triggers cleanly
        upd = client.put(
            "/api/v1/settings",
            headers={"X-CSRF-Token": csrf},
            json={
                "monitoring_interval_seconds": 3,
                "max_terminal_sessions": 2,
                "max_upload_mb": 50,
                "docker_enabled": False,
                "allowed_file_roots": ["/home", "/tmp"],
                "cpu_warning_percent": 50.0,
                "ram_warning_percent": 50.0,
                "disk_warning_percent": 50.0,
            },
        )
        assert upd.status_code == 200

        with client.websocket_connect("/api/v1/ws/monitoring") as ws:
            msg = ws.receive_json()
            assert msg["type"] == "telemetry"
            assert msg["snapshot"]["interval_seconds"] == 3
