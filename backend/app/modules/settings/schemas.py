from __future__ import annotations

from typing import List

from pydantic import BaseModel, Field, field_validator

from app.modules.auth.schemas import USERNAME_RE, RoleType


class RuntimeSettingsOut(BaseModel):
    monitoring_interval_seconds: int
    max_terminal_sessions: int
    max_upload_mb: int
    docker_enabled: bool
    allowed_file_roots: List[str]
    cpu_warning_percent: float
    ram_warning_percent: float
    disk_warning_percent: float


class RuntimeSettingsUpdate(BaseModel):
    monitoring_interval_seconds: int = Field(ge=3, le=5)
    max_terminal_sessions: int = Field(ge=1, le=4)
    max_upload_mb: int = Field(ge=1, le=200)
    docker_enabled: bool
    allowed_file_roots: List[str] = Field(min_length=1, max_length=10)
    cpu_warning_percent: float = Field(ge=50.0, le=99.0)
    ram_warning_percent: float = Field(ge=50.0, le=99.0)
    disk_warning_percent: float = Field(ge=50.0, le=99.0)

    @field_validator("allowed_file_roots")
    @classmethod
    def validate_roots(cls, roots: List[str]) -> List[str]:
        cleaned: list[str] = []
        for root in roots:
            val = root.strip()
            if not val.startswith("/") and not (len(val) >= 2 and val[1] == ":"):
                raise ValueError(f"File root must be an absolute path: {val!r}")
            cleaned.append(val)
        return cleaned


class CreateUserRequest(BaseModel):
    username: str = Field(min_length=3, max_length=32)
    password: str = Field(min_length=10, max_length=128)
    role: RoleType = "operator"

    @field_validator("username")
    @classmethod
    def check_username(cls, value: str) -> str:
        if not USERNAME_RE.match(value):
            raise ValueError("Username must be 3-32 chars (letters, digits, _, ., -).")
        return value


class UpdateUserRequest(BaseModel):
    role: RoleType | None = None
    is_active: bool | None = None
    password: str | None = Field(default=None, min_length=10, max_length=128)
