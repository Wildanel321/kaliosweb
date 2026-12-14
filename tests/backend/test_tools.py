from __future__ import annotations

from pathlib import Path
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import create_app


class _FakeHelper:
    def __init__(self, returncode: int = 0) -> None:
        self.calls: list[tuple[str, dict]] = []
        self.returncode = returncode

    async def call(self, action: str, params: dict | None = None) -> dict:
        self.calls.append((action, params or {}))
        return {"returncode": self.returncode, "stdout": f"ok {action}", "stderr": ""}


def test_tools_catalog_and_install_rbac(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(settings, "db_path", tmp_path / "tools.db")
    fake_helper = _FakeHelper()
    monkeypatch.setattr("app.modules.tools.router.get_helper_client", lambda: fake_helper)

    app = create_app()
    with TestClient(app) as client:
        assert client.get("/api/v1/tools").status_code == 401

        setup = client.post(
            "/api/v1/auth/setup",
            json={"username": "kaliadmin", "password": "StrongPass123"},
        )
        csrf = setup.json()["csrf_token"]

        res = client.get("/api/v1/tools")
        assert res.status_code == 200
        body = res.json()
        assert len(body["items"]) >= 15
        assert "Information Gathering" in body["categories"]

        # Invalid/unknown package rejected
        bad = client.post("/api/v1/tools/nmap;id/install", headers={"X-CSRF-Token": csrf})
        assert bad.status_code == 400

        # Valid tool install calls helper
        inst = client.post("/api/v1/tools/nmap/install", headers={"X-CSRF-Token": csrf})
        assert inst.status_code == 200
        assert fake_helper.calls[0] == ("apt.install", {"packages": ["nmap"]})

        # Operator cannot install/remove tools (admin only)
        client.post(
            "/api/v1/settings/users",
            headers={"X-CSRF-Token": csrf},
            json={"username": "op1", "password": "OperatorPass123", "role": "operator"},
        )
        client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf})
        op_login = client.post(
            "/api/v1/auth/login",
            json={"username": "op1", "password": "OperatorPass123"},
        )
        op_csrf = op_login.json()["csrf_token"]
        assert (
            client.post("/api/v1/tools/nmap/remove", headers={"X-CSRF-Token": op_csrf}).status_code
            == 403
        )
