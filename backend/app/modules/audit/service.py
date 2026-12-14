from __future__ import annotations

from pathlib import Path
from typing import Any

from app.core.database import get_db_connection


def record_audit(
    db_path: Path,
    *,
    module: str,
    action: str,
    status: str = "success",
    user_id: int | None = None,
    username: str = "system",
    target: str = "",
    ip_address: str = "",
    details: str = "",
) -> None:
    with get_db_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO audit_logs (user_id, username, module, action, target, status, ip_address, details)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (user_id, username, module, action, target[:256], status, ip_address[:64], details[:1024]),
        )


def query_audit_logs(
    db_path: Path,
    *,
    module: str | None = None,
    status: str | None = None,
    search: str | None = None,
    limit: int = 100,
    offset: int = 0,
) -> dict[str, Any]:
    clauses: list[str] = []
    params: list[Any] = []

    if module:
        clauses.append("module = ?")
        params.append(module)
    if status:
        clauses.append("status = ?")
        params.append(status)
    if search:
        clauses.append("(username LIKE ? OR action LIKE ? OR target LIKE ? OR details LIKE ?)")
        like = f"%{search}%"
        params.extend([like, like, like, like])

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    limit = max(1, min(limit, 500))
    offset = max(0, offset)

    with get_db_connection(db_path) as conn:
        total = conn.execute(
            f"SELECT COUNT(*) FROM audit_logs {where_sql}",
            params,
        ).fetchone()[0]

        rows = conn.execute(
            f"""
            SELECT id, timestamp, user_id, username, module, action, target, status, ip_address, details
            FROM audit_logs
            {where_sql}
            ORDER BY id DESC
            LIMIT ? OFFSET ?
            """,
            [*params, limit, offset],
        ).fetchall()

    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "items": [dict(row) for row in rows],
    }
