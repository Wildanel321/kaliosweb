# KaliWebOS Learning Log

Immutable timestamped log of PRAR (Perceive, Reason, Act, Refine) cycles for KaliWebOS.

## 2026-12-14 - Project Initiation & Architecture Alignment
- **Perceive**: User requested KaliWebOS, a full-featured web management platform for real headless Kali Linux constrained to 2 vCPU, 2 GB RAM, and 20 GB disk. No pre-existing files in workspace `i:\kaliosweb`. Local environment has Python 3.14, Node.js 24, `uv`, and WSL2 `kali-linux` (2026.3 Rolling) available for Linux verification.
- **Reason**: Chose Option A (Unix socket privileged helper daemon `kaliwebos-helper` with strict JSON-RPC allowlist) over `sudoers` shell wrappers to eliminate shell-injection surfaces and isolate root privileges cleanly from the unprivileged `kaliwebos` FastAPI user.
- **Act**: Beginning sequential 12-stage implementation starting with Stage 1 (Project Foundation, Documentation, and Skeleton).
- **Refine**: Confirmed all Stage 1 foundation tests and static SvelteKit build succeeded before advancing.

## 2026-12-14 - Stages 2-12 Implementation & Verification
- **Perceive**: Implemented authentication (Argon2id + HttpOnly session + CSRF + RBAC + rate limiting), psutil monitoring WS stream, native POSIX PTY terminal, Kali Tools Center, safe File Manager, Process & Systemd Service Manager, Network Center, APT Package Manager, optional Docker Labs, and `deploy/` scripts (`install.sh`, `update.sh`, `uninstall.sh`, systemd, Caddy).
- **Reason**: During Stage 4 testing on Windows, `TerminalManager` originally called `os.kill(sess.pid, signal.SIGTERM)` on a synthetic test PID set to `os.getpid()` and used `os.WNOHANG` unconditionally. Added `sess.pid != os.getpid()` guard and `hasattr(os, "WNOHANG")` check, plus an `autouse` rate-limiter reset fixture in `tests/conftest.py`.
- **Act**: Normalized LF line endings across `deploy/*`, verified `bash -n` on all shell scripts in WSL2 `kali-linux`, verified real POSIX `pty.openpty()`, `kaliwebos_helper.server` Unix socket JSON-RPC, `dpkg-query`, `ip -j route`, and `psutil` inside WSL2 `kali-linux`, and ran full `pytest` and `svelte-check`/`vite build`.
- **Refine**: All unit/integration tests, memory-bound checks, antislop UI hygiene checks, and static production build passed cleanly.
