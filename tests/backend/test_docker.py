from __future__ import annotations

import json
from pathlib import Path
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import create_app


class _FakeHelper:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict]] = []

    async def call(self, action: str, params: dict | None = None) -> dict:
        self.calls.append((action, params or {}))
        op = (params or {}).get("op")
        if op == "ps":
            row = json.dumps({"ID": "abc123", "Names": "dvwa", "Image": "vulnerables/web-dvwa", "State": "exited", "Status": "Exited (0)"})
            return {"returncode": 0, "stdout": row + "\n", "stderr": ""}
        if op == "images":
            row = json.dumps({"Repository": "vulnerables/web-dvwa", "Tag": "latest", "Size": "512MB"})
            return {"returncode": 0, "stdout": row + "\n", "stderr": ""}
        return {"returncode": 0, "stdout": "container log line\n", "stderr": ""}


def test_docker_disabled_by_default_and_container_lifecycle(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(settings, "db_path", tmp_path / "docker.db")
    fake_helper = _FakeHelper()
    monkeypatch.setattr("app.modules.docker.service.get_helper_client", lambda: fake_helper)
    monkeypatch.setattr("app.modules.docker.router.get_helper_client", lambda: fake_helper)

    app = create_app()
    with TestClient(app) as client:
        setup = client.post(
            "/api/v1/auth/setup",
            json={"username": "kaliadmin", "password": "StrongPass123"},
        )
        csrf = setup.json()["csrf_token"]

        # Disabled by default
        st = client.get("/api/v1/docker/status")
        assert st.status_code == 200
        assert st.json()["enabled"] is False

        # Container actions blocked while disabled (409)
        assert (
            client.post(
                "/api/v1/docker/containers/dvwa/start",
                headers={"X-CSRF-Token": csrf},
            ).status_code
            == 409
        )

        # Admin enables Docker engine
        en = client.post("/api/v1/docker/engine/start", headers={"X-CSRF-Token": csrf})
        assert en.status_code == 200

        st2 = client.get("/api/v1/docker/status")
        assert st2.status_code == 200
        assert st2.json()["enabled"] is True
        assert st2.json()["containers"][0]["Names"] == "dvwa"

        # Invalid container ref rejected
        assert (
            client.post(
                "/api/v1/docker/containers/-bad/start",
                headers={"X-CSRF-Token": csrf},
            ).status_code
            == 400
        )

        # Start container & read logs
        assert (
            client.post(
                "/api/v1/docker/containers/dvwa/start",
                headers={"X-CSRF-Token": csrf},
            ).status_code
            == 200
        )
        logs = client.get("/api/v1/docker/containers/dvwa/logs")
        assert logs.status_code == 200
        assert "container log line" in logs.json()["logs"]
