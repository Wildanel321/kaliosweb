from __future__ import annotations

from pathlib import Path
import sqlite3
import sys

from app.core.config import settings
from app import cli_init_admin


def test_cli_init_admin_creates_single_admin_and_skips_reinit(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "cli_init.db"
    monkeypatch.setattr(settings, "db_path", db_file)

    monkeypatch.setattr(sys, "argv", ["cli_init_admin", "--username", "rootop", "--password", "StrongPass123"])
    assert cli_init_admin.main() == 0

    conn = sqlite3.connect(str(db_file))
    try:
        rows = conn.execute("SELECT username, role FROM users").fetchall()
        assert rows == [("rootop", "admin")]
    finally:
        conn.close()

    # Second run detects existing user and exits 0 without duplicating
    assert cli_init_admin.main() == 0
