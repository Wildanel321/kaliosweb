from __future__ import annotations

import argparse
import getpass
import sys

from app.core.config import settings
from app.core.database import get_db_connection, init_db
from app.core.security import hash_password, validate_password_strength
from app.modules.audit.service import record_audit
from app.modules.auth.schemas import USERNAME_RE


def main() -> int:
    parser = argparse.ArgumentParser(description="Initialize KaliWebOS database and admin account.")
    parser.add_argument("--username", required=False, help="Administrator username")
    parser.add_argument("--password", required=False, help="Administrator password")
    args = parser.parse_args()

    db_path = settings.resolved_db_path()
    init_db(db_path)

    with get_db_connection(db_path) as conn:
        count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        if count > 0:
            print("KaliWebOS already has an initialized user account. Skipping setup.")
            return 0

    username = (args.username or input("Administrator username [kaliadmin]: ")).strip() or "kaliadmin"
    if not USERNAME_RE.match(username):
        print("Invalid username (3-32 chars: letters, digits, _, ., -).", file=sys.stderr)
        return 1

    password = args.password
    if not password:
        password = getpass.getpass("Administrator password (min 10 chars, upper+lower+digit): ")
        confirm = getpass.getpass("Confirm password: ")
        if password != confirm:
            print("Passwords do not match.", file=sys.stderr)
            return 1

    err = validate_password_strength(password)
    if err:
        print(err, file=sys.stderr)
        return 1

    pw_hash = hash_password(password)
    with get_db_connection(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO users (username, password_hash, role, is_active) VALUES (?, ?, 'admin', 1)",
            (username, pw_hash),
        )
        uid = int(cur.lastrowid)

    record_audit(
        db_path,
        module="auth",
        action="cli_setup",
        status="success",
        user_id=uid,
        username=username,
        target="admin_account",
        details="Initialized via install.sh setup wizard.",
    )
    print(f"Administrator account '{username}' created.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
