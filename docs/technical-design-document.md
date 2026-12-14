# Technical Design Document (TDD) - KaliWebOS

## 1. Directory Layout
- `backend/`: FastAPI application (`app/main.py`, `app/core/*`, `app/modules/*`).
- `helper/`: Privileged Unix socket daemon (`kaliwebos_helper/server.py`, `handlers/*`, `client.py`).
- `frontend/`: SvelteKit TypeScript + Tailwind CSS static web app.
- `deploy/`: `install.sh`, `update.sh`, `uninstall.sh`, `systemd/*.service`, `caddy/Caddyfile`.
- `tests/`: `pytest` unit and integration tests.

## 2. Backend Module Boundaries
- `auth`: password hashing, session lifecycle, CSRF tokens, RBAC dependencies (`require_role`), initial setup status/creation.
- `monitoring`: `psutil` snapshot collector, ring buffer, resource warning evaluation, `/api/v1/monitoring/*` + `/api/v1/ws/monitoring`.
- `terminal`: PTY session registry, max-session cap (2 default), resize/read/write async bridge, `/api/v1/terminal/*` + `/api/v1/ws/terminal/{id}`.
- `tools`: Kali metapackages and categorized security tools catalog, `dpkg-query` status detection, install/remove task runner via helper.
- `files`: canonical path resolver (`Path.resolve()` + root boundary check), listing, upload streaming with byte limit, download, rename, delete, text preview.
- `processes`: `psutil` process list, signal delivery with protected PID guard (`PID 1`, backend PID, helper PID).
- `services`: `systemctl` list/status/action and `journalctl` tail via helper.
- `network`: `psutil` / `ip` interface, route, DNS `/etc/resolv.conf`, `ss` sockets, validated `ping`/`tracepath`.
- `packages`: `apt-cache` search/info, `apt-get` update/install/remove job execution via helper with live log stream.
- `docker`: optional daemon probe, container/image list, start/stop/restart/logs via helper.
- `audit`: append-only SQLite activity logger and query API.
- `settings`: runtime configuration persisted in SQLite (`settings` table) + user administration.

## 3. Testing Strategy
- Every stage adds unit and API integration tests under `tests/`.
- Privileged helper allowlist validators are unit-tested for injection/bypass rejection.
- Frontend checks run `npm run check` and `npm run build` per UI stage, plus accessibility & antislop Delivery Gate verification.
- Linux-specific runtime features (PTY, psutil, apt-get, interfaces) are verified directly inside WSL2 `kali-linux`.
