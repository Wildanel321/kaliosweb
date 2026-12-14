from __future__ import annotations

import os
from pathlib import Path
from typing import List

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings tuned for 2 vCPU / 2 GB RAM / 20 GB disk constraints."""

    model_config = SettingsConfigDict(
        env_prefix="KALIWEBOS_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "KaliWebOS"
    app_version: str = "0.1.0"
    api_prefix: str = "/api/v1"
    environment: str = "production"

    # Server & hardware limits
    host: str = "127.0.0.1"
    port: int = 8000
    workers: int = 1  # Strictly 1 worker for 2 GB RAM constraint

    # Paths
    data_dir: Path = Field(default_factory=lambda: Path(os.environ.get("KALIWEBOS_DATA_DIR", "./data")))
    db_path: Path | None = None
    helper_socket: Path = Field(default_factory=lambda: Path("/run/kaliwebos/helper.sock"))
    allowed_file_roots: List[str] = Field(default_factory=lambda: ["/home", "/tmp", "/var/log"])

    # Security & sessions
    session_cookie_name: str = "kaliwebos_session"
    csrf_cookie_name: str = "kaliwebos_csrf"
    session_ttl_seconds: int = 28800  # 8 hours
    cookie_secure: bool = False  # Set True in production behind HTTPS Caddy
    login_rate_limit_attempts: int = 8
    login_rate_limit_window_seconds: int = 300

    # Resource caps
    monitoring_interval_seconds: int = 4  # 3-5s target
    max_terminal_sessions: int = 2
    terminal_idle_timeout_seconds: int = 1800
    max_upload_bytes: int = 50 * 1024 * 1024  # 50 MB
    docker_enabled_by_default: bool = False

    # Warning thresholds
    cpu_warning_percent: float = 85.0
    ram_warning_percent: float = 85.0
    disk_warning_percent: float = 85.0

    @field_validator("monitoring_interval_seconds")
    @classmethod
    def clamp_monitoring_interval(cls, value: int) -> int:
        if value < 3 or value > 5:
            raise ValueError("monitoring_interval_seconds must be between 3 and 5")
        return value

    @field_validator("max_terminal_sessions")
    @classmethod
    def validate_terminal_cap(cls, value: int) -> int:
        if value < 1 or value > 4:
            raise ValueError("max_terminal_sessions must be between 1 and 4")
        return value

    def resolved_db_path(self) -> Path:
        if self.db_path is not None:
            return self.db_path
        return self.data_dir / "kaliwebos.db"


settings = Settings()
