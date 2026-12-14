# KaliWebOS

Web-based control plane for managing real headless Kali Linux systems (`kali-linux-core`) from a browser, engineered for low-resource hardware (2 vCPU, 2 GB RAM, 20 GB storage).

## Architecture

- **Frontend (`frontend/`)**: SvelteKit + TypeScript + Tailwind CSS built via `@sveltejs/adapter-static` into static assets served by Caddy. Node.js is required only during build/development.
- **Backend (`backend/`)**: Python FastAPI running as a single Uvicorn worker under unprivileged user `kaliwebos`, using SQLite (WAL mode), `psutil`, and native Linux PTYs.
- **Privileged Helper (`helper/`)**: Dedicated `kaliwebos-helper` daemon running as `root` on Unix socket `/run/kaliwebos/helper.sock` (`0660 root:kaliwebos`) with strict JSON-RPC allowlists (`apt`, `systemctl`, `journalctl`, `ping`/`tracepath`, `docker`) and `shell=False`.
- **Deployment (`deploy/`)**: Automated `install.sh`, `update.sh`, `uninstall.sh`, `setup_swap.sh`, systemd unit files, and Caddy HTTPS reverse proxy configuration.

## Features

1. **Dashboard**: Real-time CPU, memory, swap, disk partitions, network RX/TX rates, uptime, and resource warnings over WebSocket (3 to 5s interval).
2. **Web Terminal**: Multi-tab native Kali Linux shell via `xterm.js` and POSIX PTY (default cap: 2 concurrent sessions).
3. **Tools Center**: Detects installed Kali security packages and metapackages via `dpkg-query` and installs/removes them via APT.
4. **File Manager**: Browse, upload (size-bounded), download, preview, rename, and delete within configured root directories with symlink/traversal guards.
5. **Process Manager**: Filter and sort live host processes and send `SIGTERM`/`SIGKILL` with protected PID guards.
6. **Service Manager**: Inspect `systemd` service units, control lifecycle (`start`/`stop`/`restart`), and view `journalctl` logs.
7. **Network Center**: Inspect interfaces, IPv4/IPv6 addresses, kernel routes, `/etc/resolv.conf` DNS, listening TCP sockets, and run validated `ping`, `tracepath`, and TCP port probes.
8. **Package Manager**: Search APT repositories, inspect installed/upgradable packages, and run serialized `apt-get update`/`upgrade`/`install`/`remove`.
9. **Docker Labs (Optional)**: Disabled by default to preserve RAM; admins can toggle the Docker daemon and manage containers/logs with memory warnings.
10. **Activity Logs & Settings**: SQLite audit trail, Argon2id password management, RBAC (`admin`, `operator`, `viewer`), and tunable resource caps.

## Installation on Kali Linux Headless

Run as `root` on a genuine Kali Linux system:

```bash
git clone <repo-url> kaliwebos
cd kaliwebos
sudo bash deploy/install.sh
```

Optional environment variables before running `install.sh`:
- `KALIWEBOS_DOMAIN`: Domain/FQDN for automatic Let's Encrypt TLS (defaults to `:443` with Caddy `tls internal`).
- `KALIWEBOS_ENABLE_SWAP=1`: Automatically create a 1 GB `/swapfile` on <= 2.5 GB RAM systems with no active swap.
- `KALIWEBOS_ADMIN_USER` / `KALIWEBOS_ADMIN_PASS`: Non-interactive initial administrator provisioning.

### Updating and Uninstalling

- Safe update (preserves `/var/lib/kaliwebos/kaliwebos.db`):
  ```bash
  sudo bash deploy/update.sh
  ```
- Uninstall (prompts before removing `/var/lib/kaliwebos` and `/etc/kaliwebos`):
  ```bash
  sudo bash deploy/uninstall.sh
  ```

## Security & Remote Access Posture

- Backend listens strictly on `127.0.0.1:8000` behind Caddy HTTPS; never expose port `8000` publicly.
- Restrict external/remote access through a VPN or secure tunnel (such as WireGuard or Tailscale) and host firewall rules.
- All state-changing HTTP endpoints enforce session authentication (`HttpOnly` cookie), double-submit CSRF tokens (`X-CSRF-Token`), RBAC checks, and audit logging.

## Local Development & Verification

```bash
# Backend & Helper tests
uv sync
.venv/bin/pytest -v   # or .venv\Scripts\pytest.exe -v on Windows

# Frontend typecheck & static build
cd frontend
npm install
npm run check
npm run build
```

See [docs/](docs/) for the SRS, PRD, ADD, TDD, and backlog.
