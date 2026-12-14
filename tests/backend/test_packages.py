from __future__ import annotations

from pathlib import Path
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import create_app


class _FakeHelper:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict]] = []

    async def call(self, action: str, params: dict | None = None) -> dict:
        self.calls.append((action, params or {}))
        return {"returncode": 0, "stdout": f"completed {action}", "stderr": ""}


def test_packages_validation_core_protection_and_helper_calls(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(settings, "db_path", tmp_path / "pkg.db")
    fake_helper = _FakeHelper()
    monkeypatch.setattr("app.modules.packages.router.get_helper_client", lambda: fake_helper)

    app = create_app()
    with TestClient(app) as client:
        setup = client.post(
            "/api/v1/auth/setup",
            json={"username": "kaliadmin", "password": "StrongPass123"},
        )
        csrf = setup.json()["csrf_token"]

        # Invalid search query blocked
        assert client.get("/api/v1/packages/search?q=nmap;id").status_code == 400

        # Cannot remove core packages like systemd or apt
        assert (
            client.post(
                "/api/v1/packages/remove",
                headers={"X-CSRF-Token": csrf},
                json={"packages": ["systemd"]},
            ).status_code
            == 403
        )

        # Invalid package injection blocked
        assert (
            client.post(
                "/api/v1/packages/install",
                headers={"X-CSRF-Token": csrf},
                json={"packages": ["curl;id"]},
            ).status_code
            == 400
        )

        # Valid update and install
        assert client.post("/api/v1/packages/update", headers={"X-CSRF-Token": csrf}).status_code == 200
        assert (
            client.post(
                "/api/v1/packages/install",
                headers={"X-CSRF-Token": csrf},
                json={"packages": ["jq", "tmux"]},
            ).status_code
            == 200
        )
        assert fake_helper.calls[-1] == ("apt.install", {"packages": ["jq", "tmux"]})
