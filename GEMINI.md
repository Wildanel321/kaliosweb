# KaliWebOS Project Context

## Purpose
KaliWebOS is a browser-based management platform for real headless Kali Linux systems (`kali-linux-core`). The browser acts as the control interface while the backend executes genuine Linux system operations on the host. It is not an emulator or custom Linux distribution.

## Target Environment
- OS: Kali Linux Headless (`kali-rolling`) with `kali-linux-core`
- Hardware Baseline: 2 vCPU, 2 GB RAM, 20 GB storage
- Access: LAN and remote access via HTTPS reverse proxy / VPN tunnel

## Architecture Overview
- `frontend/`: SvelteKit + TypeScript + Tailwind CSS built via `@sveltejs/adapter-static` into static assets (`frontend/build`). Node.js is used only at build/dev time.
- `backend/`: Python FastAPI (single Uvicorn worker), SQLite (WAL mode), `psutil`, native `pty`, REST `/api/v1/*`, and WebSockets `/api/v1/ws/*`. Runs unprivileged under dedicated service user `kaliwebos`.
- `helper/`: Privileged helper daemon (`kaliwebos-helper`) running as `root` on Unix socket `/run/kaliwebos/helper.sock` (`0660 root:kaliwebos`) with strict JSON-RPC command allowlists and no shell execution.
- `deploy/`: `install.sh`, `update.sh`, `uninstall.sh`, `systemd` unit files, `Caddyfile`, and optional swap setup.

## Key Directories
- `backend/app/core/`: configuration, SQLite database, security, middleware, audit logging
- `backend/app/modules/`: isolated domain modules (`auth`, `monitoring`, `terminal`, `tools`, `files`, `processes`, `services`, `network`, `packages`, `docker`, `audit`, `settings`)
- `helper/kaliwebos_helper/`: privileged allowlist handlers (`apt`, `systemd`, `network`, `docker`, `system`)
- `frontend/src/`: SvelteKit routes, API client, stores, and UI components
- `tests/`: `pytest` unit and integration tests for backend and helper
- `docs/`: SRS, PRD, ADD, TDD, and backlog

## Conventions
- All API routes are versioned under `/api/v1`.
- Never execute shell strings from user input (`shell=False`, strict argument validation).
- Resource discipline: 1 FastAPI worker, max 2 active terminals by default, 3 to 5s monitoring interval, Docker disabled by default.
- UI adheres to `DESIGN.md` and `antislop` rules (WCAG AA contrast, explicit loading/empty/error states, keyboard accessibility, no fake metrics).
