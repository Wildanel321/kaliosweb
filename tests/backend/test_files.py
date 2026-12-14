from __future__ import annotations

from pathlib import Path
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import create_app


def test_file_manager_traversal_upload_limit_and_crud(tmp_path: Path, monkeypatch) -> None:
    root_dir = tmp_path / "safe_root"
    root_dir.mkdir()
    outside_file = tmp_path / "secret.txt"
    outside_file.write_text("TOP_SECRET", encoding="utf-8")

    monkeypatch.setattr(settings, "db_path", tmp_path / "files.db")
    monkeypatch.setattr(settings, "allowed_file_roots", [str(root_dir)])

    app = create_app()
    with TestClient(app) as client:
        setup = client.post(
            "/api/v1/auth/setup",
            json={"username": "kaliadmin", "password": "StrongPass123"},
        )
        csrf = setup.json()["csrf_token"]

        # Traversal outside allowed root must fail with 403
        trav = client.get(f"/api/v1/files/list?path={root_dir}/..")
        assert trav.status_code == 403
        assert client.get(f"/api/v1/files/preview?path={outside_file}").status_code == 403

        # Create subdirectory
        mk = client.post(
            "/api/v1/files/mkdir",
            headers={"X-CSRF-Token": csrf},
            json={"parent": str(root_dir), "name": "scans"},
        )
        assert mk.status_code == 201
        scans_dir = mk.json()["path"]

        # Upload file
        up = client.post(
            "/api/v1/files/upload",
            headers={"X-CSRF-Token": csrf},
            data={"path": scans_dir},
            files={"file": ("notes.txt", b"nmap -sV 10.0.0.1\n", "text/plain")},
        )
        assert up.status_code == 201
        uploaded_path = up.json()["path"]

        # Preview & download
        prev = client.get(f"/api/v1/files/preview?path={uploaded_path}")
        assert prev.status_code == 200
        assert "nmap -sV" in prev.json()["content"]

        dl = client.get(f"/api/v1/files/download?path={uploaded_path}")
        assert dl.status_code == 200
        assert dl.content == b"nmap -sV 10.0.0.1\n"

        # Rename & delete
        ren = client.post(
            "/api/v1/files/rename",
            headers={"X-CSRF-Token": csrf},
            json={"path": uploaded_path, "new_name": "renamed.txt"},
        )
        assert ren.status_code == 200
        renamed_path = ren.json()["new_path"]

        # Cannot delete root directory
        assert client.delete(f"/api/v1/files?path={root_dir}", headers={"X-CSRF-Token": csrf}).status_code == 403

        # Can delete renamed file
        assert client.delete(f"/api/v1/files?path={renamed_path}", headers={"X-CSRF-Token": csrf}).status_code == 200

        # Upload size cap check (set max_upload_mb=1 and upload 1.2 MB)
        client.put(
            "/api/v1/settings",
            headers={"X-CSRF-Token": csrf},
            json={
                "monitoring_interval_seconds": 4,
                "max_terminal_sessions": 2,
                "max_upload_mb": 1,
                "docker_enabled": False,
                "allowed_file_roots": [str(root_dir)],
                "cpu_warning_percent": 85.0,
                "ram_warning_percent": 85.0,
                "disk_warning_percent": 85.0,
            },
        )
        big = client.post(
            "/api/v1/files/upload",
            headers={"X-CSRF-Token": csrf},
            data={"path": scans_dir},
            files={"file": ("big.bin", b"A" * (1024 * 1024 + 4096), "application/octet-stream")},
        )
        assert big.status_code == 413
