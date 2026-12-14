from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import os
from pathlib import Path
import shutil
import signal
import struct
import subprocess
import time
from typing import Dict

try:
    import fcntl
    import pty
    import termios
    POSIX_PTY_AVAILABLE = True
except ImportError:
    fcntl = None  # type: ignore[assignment]
    pty = None  # type: ignore[assignment]
    termios = None  # type: ignore[assignment]
    POSIX_PTY_AVAILABLE = False

from app.core.config import settings
from app.core.security import generate_token
from app.modules.settings.service import get_runtime_settings


class TerminalLimitError(RuntimeError):
    """Raised when active terminal count reaches configured limit."""


class TerminalUnsupportedError(RuntimeError):
    """Raised on non-POSIX platforms without pty support."""


def _detect_kali_shell() -> str:
    for candidate in ("/bin/zsh", "/usr/bin/zsh", "/bin/bash", "/bin/sh"):
        if Path(candidate).exists():
            return candidate
    return shutil.which("bash") or shutil.which("sh") or "/bin/sh"


@dataclass
class PtySession:
    id: str
    user_id: int
    username: str
    title: str
    pid: int
    master_fd: int
    cols: int
    rows: int
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    last_activity: float = field(default_factory=time.monotonic)
    closed: bool = False

    def touch(self) -> None:
        self.last_activity = time.monotonic()

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "username": self.username,
            "title": self.title,
            "pid": self.pid,
            "cols": self.cols,
            "rows": self.rows,
            "created_at": self.created_at,
        }


class TerminalManager:
    """Manages native Linux PTY sessions within strict memory/session bounds."""

    def __init__(self) -> None:
        self.sessions: Dict[str, PtySession] = {}

    def max_sessions(self) -> int:
        return get_runtime_settings(settings.resolved_db_path()).max_terminal_sessions

    def cleanup_dead_and_idle(self) -> None:
        now = time.monotonic()
        idle_limit = settings.terminal_idle_timeout_seconds
        to_close: list[str] = []

        for sid, sess in list(self.sessions.items()):
            if sess.closed:
                to_close.append(sid)
                continue
            if (now - sess.last_activity) > idle_limit:
                to_close.append(sid)
                continue
            if hasattr(os, "WNOHANG"):
                try:
                    pid_done, _ = os.waitpid(sess.pid, os.WNOHANG)
                    if pid_done != 0:
                        to_close.append(sid)
                except ChildProcessError:
                    to_close.append(sid)
                except OSError:
                    pass

        for sid in to_close:
            self.close_session(sid)

    def list_sessions(self, user_id: int | None = None, is_admin: bool = False) -> list[dict]:
        self.cleanup_dead_and_idle()
        items = []
        for sess in self.sessions.values():
            if is_admin or user_id is None or sess.user_id == user_id:
                items.append(sess.to_dict())
        return items

    def create_session(
        self,
        *,
        user_id: int,
        username: str,
        cols: int = 100,
        rows: int = 30,
        title: str | None = None,
    ) -> PtySession:
        self.cleanup_dead_and_idle()
        limit = self.max_sessions()
        if len(self.sessions) >= limit:
            raise TerminalLimitError(
                f"Active terminal limit reached ({len(self.sessions)}/{limit}). Close a tab first."
            )

        if not POSIX_PTY_AVAILABLE:
            raise TerminalUnsupportedError("Native POSIX PTY is available only on Linux/Unix hosts.")

        cols = max(20, min(cols, 300))
        rows = max(5, min(rows, 120))
        shell = _detect_kali_shell()
        master_fd, slave_fd = pty.openpty()

        winsize = struct.pack("HHHH", rows, cols, 0, 0)
        fcntl.ioctl(slave_fd, termios.TIOCSWINSZ, winsize)

        env = os.environ.copy()
        env["TERM"] = "xterm-256color"
        env["COLORTERM"] = "truecolor"
        env.setdefault("HOME", os.path.expanduser("~"))
        env["SHELL"] = shell

        def _preexec() -> None:
            os.setsid()
            fcntl.ioctl(slave_fd, termios.TIOCSCTTY, 0)

        try:
            proc = subprocess.Popen(
                [shell, "-l"],
                stdin=slave_fd,
                stdout=slave_fd,
                stderr=slave_fd,
                close_fds=True,
                preexec_fn=_preexec,
                env=env,
                cwd=env.get("HOME", "/tmp"),
            )
        except Exception:
            os.close(master_fd)
            os.close(slave_fd)
            raise
        finally:
            try:
                os.close(slave_fd)
            except OSError:
                pass

        os.set_blocking(master_fd, False)
        sid = generate_token(12)
        session = PtySession(
            id=sid,
            user_id=user_id,
            username=username,
            title=title or f"kali-{len(self.sessions) + 1}",
            pid=proc.pid,
            master_fd=master_fd,
            cols=cols,
            rows=rows,
        )
        self.sessions[sid] = session
        return session

    def get_session(self, session_id: str) -> PtySession | None:
        return self.sessions.get(session_id)

    def resize_session(self, session_id: str, cols: int, rows: int) -> None:
        sess = self.sessions.get(session_id)
        if not sess or sess.closed or not POSIX_PTY_AVAILABLE:
            return
        cols = max(20, min(cols, 300))
        rows = max(5, min(rows, 120))
        sess.cols = cols
        sess.rows = rows
        sess.touch()
        try:
            fcntl.ioctl(sess.master_fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
        except OSError:
            pass

    def close_session(self, session_id: str) -> bool:
        sess = self.sessions.pop(session_id, None)
        if not sess:
            return False
        sess.closed = True
        if sess.master_fd >= 0:
            try:
                os.close(sess.master_fd)
            except OSError:
                pass
        if sess.pid > 0 and sess.pid != os.getpid():
            try:
                os.kill(sess.pid, signal.SIGTERM)
                if hasattr(os, "WNOHANG"):
                    os.waitpid(sess.pid, os.WNOHANG)
            except OSError:
                pass
        return True

    def close_all(self) -> None:
        for sid in list(self.sessions.keys()):
            self.close_session(sid)


terminal_manager = TerminalManager()
