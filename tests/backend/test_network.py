from __future__ import annotations

from pathlib import Path
import socket
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import create_app


class _FakeHelper:
    async def call(self, action: str, params: dict | None = None) -> dict:
        target = (params or {}).get("target", "")
        return {"returncode": 0, "stdout": f"PING {target} 64 bytes ok", "stderr": ""}


def test_network_overview_and_safe_diagnostics(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(settings, "db_path", tmp_path / "net.db")
    monkeypatch.setattr("app.modules.network.service.get_helper_client", lambda: _FakeHelper())

    app = create_app()
    with TestClient(app) as client:
        setup = client.post(
            "/api/v1/auth/setup",
            json={"username": "kaliadmin", "password": "StrongPass123"},
        )
        csrf = setup.json()["csrf_token"]

        ov = client.get("/api/v1/network/overview")
        assert ov.status_code == 200
        body = ov.json()
        assert len(body["interfaces"]) >= 1

        # Injection attempt blocked
        bad = client.post(
            "/api/v1/network/diagnostics",
            headers={"X-CSRF-Token": csrf},
            json={"tool": "ping", "target": "127.0.0.1;id", "count": 2},
        )
        assert bad.status_code == 400

        # Flag injection blocked
        bad_flag = client.post(
            "/api/v1/network/diagnostics",
            headers={"X-CSRF-Token": csrf},
            json={"tool": "ping", "target": "-c 1 127.0.0.1", "count": 2},
        )
        assert bad_flag.status_code == 400

        # Valid ping via helper
        ok_ping = client.post(
            "/api/v1/network/diagnostics",
            headers={"X-CSRF-Token": csrf},
            json={"tool": "ping", "target": "127.0.0.1", "count": 2},
        )
        assert ok_ping.status_code == 200
        assert "PING 127.0.0.1" in ok_ping.json()["output"]

        # Real TCP probe against ephemeral local listener
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as srv:
            srv.bind(("127.0.0.1", 0))
            srv.listen(1)
            port = srv.getsockname()[1]
            tcp = client.post(
                "/api/v1/network/diagnostics",
                headers={"X-CSRF-Token": csrf},
                json={"tool": "tcp_check", "target": "127.0.0.1", "port": port},
            )
            assert tcp.status_code == 200
            assert tcp.json()["returncode"] == 0
