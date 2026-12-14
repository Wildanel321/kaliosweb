from __future__ import annotations

from pathlib import Path
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import create_app
from app.modules.auth.router import login_rate_limiter


def _setup_client(tmp_path: Path, monkeypatch) -> TestClient:
    db_file = tmp_path / "auth_test.db"
    monkeypatch.setattr(settings, "db_path", db_file)
    login_rate_limiter._buckets.clear()
    app = create_app()
    return TestClient(app)


def test_unauthenticated_endpoints_blocked(tmp_path: Path, monkeypatch) -> None:
    with _setup_client(tmp_path, monkeypatch) as client:
        assert client.get("/api/v1/audit").status_code == 401
        assert client.get("/api/v1/settings").status_code == 401
        assert client.get("/api/v1/auth/me").status_code == 401


def test_setup_login_csrf_and_rbac_flow(tmp_path: Path, monkeypatch) -> None:
    with _setup_client(tmp_path, monkeypatch) as client:
        status_res = client.get("/api/v1/auth/status")
        assert status_res.status_code == 200
        assert status_res.json()["initialized"] is False

        # Weak password rejected
        bad_setup = client.post(
            "/api/v1/auth/setup",
            json={"username": "kaliadmin", "password": "short"},
        )
        assert bad_setup.status_code == 422

        # Initial admin creation succeeds once
        setup_res = client.post(
            "/api/v1/auth/setup",
            json={"username": "kaliadmin", "password": "StrongPass123"},
        )
        assert setup_res.status_code == 201
        csrf = setup_res.json()["csrf_token"]
        assert csrf

        # Second setup attempt fails with 409 Conflict
        second_setup = client.post(
            "/api/v1/auth/setup",
            json={"username": "attacker", "password": "StrongPass123"},
        )
        assert second_setup.status_code == 409

        # State-changing request without CSRF fails with 403
        no_csrf = client.post(
            "/api/v1/settings/users",
            json={"username": "viewer1", "password": "ViewerPass123", "role": "viewer"},
        )
        assert no_csrf.status_code == 403

        # With CSRF, admin can create viewer user
        create_viewer = client.post(
            "/api/v1/settings/users",
            headers={"X-CSRF-Token": csrf},
            json={"username": "viewer1", "password": "ViewerPass123", "role": "viewer"},
        )
        assert create_viewer.status_code == 201

        # Logout and login as viewer
        assert client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf}).status_code == 200
        assert client.get("/api/v1/auth/me").status_code == 401

        viewer_login = client.post(
            "/api/v1/auth/login",
            json={"username": "viewer1", "password": "ViewerPass123"},
        )
        assert viewer_login.status_code == 200
        viewer_csrf = viewer_login.json()["csrf_token"]

        # Viewer cannot list/create users (RBAC 403)
        assert client.get("/api/v1/settings/users").status_code == 403
        assert (
            client.post(
                "/api/v1/settings/users",
                headers={"X-CSRF-Token": viewer_csrf},
                json={"username": "escalate", "password": "StrongPass123", "role": "admin"},
            ).status_code
            == 403
        )

        # Viewer CAN read audit logs and sees denied RBAC entries
        audit_res = client.get("/api/v1/audit?status=denied")
        assert audit_res.status_code == 200
        assert audit_res.json()["total"] >= 1


def test_login_rate_limiting(tmp_path: Path, monkeypatch) -> None:
    with _setup_client(tmp_path, monkeypatch) as client:
        client.post(
            "/api/v1/auth/setup",
            json={"username": "kaliadmin", "password": "StrongPass123"},
        )
        client.cookies.clear()
        for _ in range(settings.login_rate_limit_attempts):
            r = client.post(
                "/api/v1/auth/login",
                json={"username": "kaliadmin", "password": "WrongPassword1"},
            )
            assert r.status_code == 401

        blocked = client.post(
            "/api/v1/auth/login",
            json={"username": "kaliadmin", "password": "StrongPass123"},
        )
        assert blocked.status_code == 429
