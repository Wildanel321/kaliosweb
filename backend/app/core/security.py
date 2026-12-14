from __future__ import annotations

from collections import deque
from datetime import datetime, timedelta, timezone
import hmac
import secrets
import time
from typing import Deque, Dict

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

# Tuned for 2 GB RAM host while retaining strong Argon2id resistance
_ph = PasswordHasher(time_cost=2, memory_cost=65536, parallelism=1)


def hash_password(password: str) -> str:
    return _ph.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _ph.verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def validate_password_strength(password: str) -> str | None:
    if len(password) < 10:
        return "Password must be at least 10 characters long."
    if len(password) > 128:
        return "Password must be at most 128 characters long."
    has_upper = any(c.isupper() for c in password)
    has_lower = any(c.islower() for c in password)
    has_digit = any(c.isdigit() for c in password)
    if not (has_upper and has_lower and has_digit):
        return "Password must include uppercase, lowercase, and numeric characters."
    return None


def generate_token(nbytes: int = 32) -> str:
    return secrets.token_urlsafe(nbytes)


def constant_time_equals(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def utc_expires_iso(ttl_seconds: int) -> str:
    return (datetime.now(timezone.utc) + timedelta(seconds=ttl_seconds)).strftime("%Y-%m-%d %H:%M:%S")


class SlidingWindowRateLimiter:
    """Memory-bounded sliding-window rate limiter for login endpoints."""

    def __init__(self, max_attempts: int = 8, window_seconds: int = 300, max_keys: int = 1024) -> None:
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self.max_keys = max_keys
        self._buckets: Dict[str, Deque[float]] = {}

    def _prune(self, bucket: Deque[float], now: float) -> None:
        cutoff = now - self.window_seconds
        while bucket and bucket[0] < cutoff:
            bucket.popleft()

    def is_limited(self, key: str) -> bool:
        now = time.monotonic()
        bucket = self._buckets.get(key)
        if not bucket:
            return False
        self._prune(bucket, now)
        if not bucket:
            self._buckets.pop(key, None)
            return False
        return len(bucket) >= self.max_attempts

    def record_failure(self, key: str) -> None:
        now = time.monotonic()
        if key not in self._buckets and len(self._buckets) >= self.max_keys:
            oldest_key = next(iter(self._buckets))
            self._buckets.pop(oldest_key, None)
        bucket = self._buckets.setdefault(key, deque())
        self._prune(bucket, now)
        bucket.append(now)

    def clear(self, key: str) -> None:
        self._buckets.pop(key, None)
