from __future__ import annotations

from pathlib import Path
import sys
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "helper"))

from app.modules.auth.router import login_rate_limiter  # noqa: E402


@pytest.fixture(autouse=True)
def _reset_rate_limiter() -> None:
    login_rate_limiter._buckets.clear()
