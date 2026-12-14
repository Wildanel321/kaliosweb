from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import create_app


class _FakeHelper:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict]] = []

    async def call(self, action: str, params: dict | None = None) -> dict:
        self.calls.append((action, params or {}))
        return {"returncode": 0, "stdout": "journal line 1\n", "stderr": ""}


def test_processes_list_and_protected_pid(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(settings, "db_path", tmp_path / "proc.db")
    app = create_app()

    with TestClient(app) as client:
        setup = client.post(
            "/api/v1/auth/setup",
            json={"username": "kaliadmin", "password": "StrongPass123"},
        )
        csrf = setup.json()["csrf_token"]

        res = client.get("/api/v1/processes?sort_by=memory&limit=50")
        assert res.status_code == 200
        assert res.json()["total_processes"] >= 1

        # Protected PIDs (1 and own backend PID) must return 403
        assert (
            client.post(
                "/api/v1/processes/1/signal",
                headers={"X-CSRF-Token": csrf},
                json={"signal": "TERM"},
            ).status_code
            == 403
        )
        assert (
            client.post(
                f"/api/v1/processes/{os.getpid()}/signal",
                headers={"X-CSRF-Token": csrf},
                json={"signal": "TERM"},
            ).status_code
            == 403
        )

        # Spawn harmless sleep subprocess and terminate via API
        proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
        try:
            sig = client.post(
                f"/api/v1/processes/{proc.pid}/signal",
                headers={"X-CSRF-Token": csrf},
                json={"signal": "TERM"},
            )
            assert sig.status_code == 200
            proc.wait(timeout=5)
        finally:
            if proc.poll() is None:
                proc.kill()


def test_services_control_and_rbac(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(settings, "db_path", tmp_path / "svc.db")
    fake_helper = _FakeHelper()
    monkeypatch.setattr("app.modules.services.router.get_helper_client", lambda: fake_helper)

    app = create_app()
    with TestClient(app) as client:
        setup = client.post(
            "/api/v1/auth/setup",
            json={"username": "kaliadmin", "password": "StrongPass123"},
        )
        csrf = setup.json()["csrf_token"]

        # Protected unit cannot be stopped
        assert (
            client.post(
                "/api/v1/services/kaliwebos-backend.service/stop",
                headers={"X-CSRF-Token": csrf},
            ).status_code
            == 403
        )

        # Valid unit restart succeeds via helper
        ok = client.post(
            "/api/v1/services/ssh.service/restart",
            headers={"X-CSRF-Token": csrf},
        )
        assert ok.status_code == 200
        assert fake_helper.calls[-1] == ("systemd.action", {"op": "restart", "unit": "ssh.service"})

        # Logs fetch works even for protected unit
        logs = client.get("/api/v1/services/kaliwebos-backend.service/logs")
        assert logs.status_code == 200
        assert "journal line 1" in logs.json()["logs"]
