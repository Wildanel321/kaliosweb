# Software Requirements Specification (SRS) - KaliWebOS

## 1. Purpose and Scope
KaliWebOS provides a secure web-based administration and operations console for a real headless Kali Linux host (`kali-linux-core`). All views interact with genuine operating system APIs, filesystems, daemons, and packages.

## 2. Functional Requirements
- **FR-01 Authentication & RBAC**: Password login (Argon2id), HttpOnly cookie sessions, CSRF protection, roles (`admin`, `operator`, `viewer`), initial setup wizard, account & password management.
- **FR-02 Dashboard Monitoring**: Real-time CPU, RAM, swap, disk, network I/O, uptime, load average, and resource warnings via `psutil` (3 to 5s interval) over REST and WebSocket.
- **FR-03 Web Terminal**: Multi-tab interactive native Linux PTY shell (`xterm.js`), configurable max active sessions (default 2), terminal resize, clean session teardown.
- **FR-04 Tools Center**: Detect installed Kali tools/metapackages via `dpkg-query` / `apt-cache`, categorize by security domain, install/remove via privileged helper with streaming logs.
- **FR-05 File Manager**: Directory browsing within configured safe roots, upload (size-bounded), download, rename, delete, text inspection, strict path traversal protection.
- **FR-06 Process Manager**: Live process table (`psutil`), filtering/sorting, safe signal delivery (`SIGTERM`/`SIGKILL`) with role checks and protected PID guards.
- **FR-07 Service Manager**: Inspect `systemd` units, start/stop/restart/enable/disable actions via privileged helper, recent journal log output.
- **FR-08 Network Center**: Enumerate interfaces, IPv4/IPv6 addresses, routes, DNS configuration, listening sockets (`ss`), and input-validated diagnostics (`ping`, `tracepath`).
- **FR-09 Package Manager**: Search APT packages, inspect details, run `apt-get update`, install/upgrade/remove packages with lock handling and streaming output.
- **FR-10 Docker Labs (Optional)**: Disabled by default; inspect engine status, enable/start daemon if installed, manage containers/images and inspect logs with memory safeguards.
- **FR-11 Activity Logs**: Persistent SQLite audit trail of administrative and operational actions, filterable by user, module, and status.
- **FR-12 Settings**: User management, security policy settings (session TTL, terminal cap, upload limit, monitoring interval), and system resource thresholds.

## 3. Non-Functional Requirements
- **Hardware Efficiency**: Must run comfortably on 2 vCPU, 2 GB RAM, 20 GB disk (1 FastAPI worker, SQLite WAL, static frontend served by Caddy).
- **Security**: Dedicated unprivileged user (`kaliwebos`), isolated privileged Unix socket helper (`kaliwebos-helper`), strict input validation, zero shell interpolation, HTTPS via Caddy, LAN/VPN tunnel posture.
- **Reliability**: Graceful degradation when optional binaries (e.g., `docker`, `systemctl` in container/WSL) are unavailable, clear UI error/empty/loading states.
