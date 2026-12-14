from __future__ import annotations

import os
from pathlib import Path
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import create_app
from app.modules.terminal.service import POSIX_PTY_AVAILABLE, PtySession, terminal_manager


def test_terminal_rbac_and_session_limit(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(settings, "db_path", tmp_path / "term.db")
    terminal_manager.close_all()

    app = create_app()
    with TestClient(app) as client:
        setup = client.post(
            "/api/v1/auth/setup",
            json={"username": "kaliadmin", "password": "StrongPass123"},
        )
        csrf = setup.json()["csrf_token"]

        # Create viewer and test RBAC block
        client.post(
            "/api/v1/settings/users",
            headers={"X-CSRF-Token": csrf},
            json={"username": "viewer1", "password": "ViewerPass123", "role": "viewer"},
        )
        client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf})
        v_login = client.post(
            "/api/v1/auth/login",
            json={"username": "viewer1", "password": "ViewerPass123"},
        )
        v_csrf = v_login.json()["csrf_token"]
        assert (
            client.post(
                "/api/v1/terminal/sessions",
                headers={"X-CSRF-Token": v_csrf},
                json={"cols": 80, "rows": 24},
            ).status_code
            == 403
        )

        # Login back as admin
        client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": v_csrf})
        a_login = client.post(
            "/api/v1/auth/login",
            json={"username": "kaliadmin", "password": "StrongPass123"},
        )
        a_csrf = a_login.json()["csrf_token"]

        if not POSIX_PTY_AVAILABLE:
            # Verify non-POSIX returns 501 and limit enforcement via synthetic sessions
            r_win = client.post(
                "/api/v1/terminal/sessions",
                headers={"X-CSRF-Token": a_csrf},
                json={"cols": 80, "rows": 24},
            )
            assert r_win.status_code == 501

            terminal_manager.sessions["s1"] = PtySession(
                id="s1", user_id=1, username="kaliadmin", title="t1", pid=999991, master_fd=-1, cols=80, rows=24
            )
            terminal_manager.sessions["s2"] = PtySession(
                id="s2", user_id=1, username="kaliadmin", title="t2", pid=999992, master_fd=-1, cols=80, rows=24
            )
            r_cap = client.post(
                "/api/v1/terminal/sessions",
                headers={"X-CSRF-Token": a_csrf},
                json={"cols": 80, "rows": 24},
            )
            assert r_cap.status_code == 409
            terminal_manager.sessions.clear()
        else:
            # Real Linux PTY test
            s1 = client.post(
                "/api/v1/terminal/sessions",
                headers={"X-CSRF-Token": a_csrf},
                json={"cols": 80, "rows": 24, "title": "tab-1"},
            )
            assert s1.status_code == 201
            sid1 = s1.json()["session"]["id"]

            s2 = client.post(
                "/api/v1/terminal/sessions",
                headers={"X-CSRF-Token": a_csrf},
                json={"cols": 80, "rows": 24, "title": "tab-2"},
            )
            assert s2.status_code == 201
            sid2 = s2.json()["session"]["id"]

            # 3rd session must fail with 409 (default cap 2)
            s3 = client.post(
                "/api/v1/terminal/sessions",
                headers={"X-CSRF-Token": a_csrf},
                json={"cols": 80, "rows": 24},
            )
            assert s3.status_code == 409

            # WebSocket interactive command on real Kali PTY
            with client.websocket_connect(f"/api/v1/ws/terminal/{sid1}") as ws:
                ws.send_json({"type": "resize", "cols": 100, "rows": 30})
                ws.send_json({"type": "input", "data": "echo KALIWEBOS_PTY_OK\n"})
                collected = ""
                for _ in range(15):
                    frame = ws.receive_json()
                    if frame.get("type") == "output":
                        collected += frame.get("data", "")
                        if "KALIWEBOS_PTY_OK" in collected:
                            break
                assert "KALIWEBOS_PTY_OK" in collected

            assert client.delete(f"/api/v1/terminal/sessions/{sid1}", headers={"X-CSRF-Token": a_csrf}).status_code == 200
            assert client.delete(f"/api/v1/terminal/sessions/{sid2}", headers={"X-CSRF-Token": a_csrf}).status_code == 200
