# Architecture Design Document (ADD) - KaliWebOS

## 1. System Topology
```
[Browser] <-- HTTPS / WSS --> [Caddy :443/:80]
                                |--> Static SvelteKit UI (/var/lib/kaliwebos/www)
                                |--> Reverse Proxy (/api/v1/*) --> [Uvicorn 1 worker 127.0.0.1:8000 (user: kaliwebos)]
                                                                       |--> SQLite (/var/lib/kaliwebos/kaliwebos.db)
                                                                       |--> psutil / PTY / safe fs
                                                                       |--> Unix Socket (/run/kaliwebos/helper.sock)
                                                                               |--> [kaliwebos-helper (root)]
                                                                                       |--> apt-get / systemctl / ip / docker
```

## 2. Privilege Separation (Option A: Helper Daemon)
- `kaliwebos` user has zero `sudo` shell privileges.
- `kaliwebos-helper` runs as a dedicated `systemd` service under `root`, exposing `/run/kaliwebos/helper.sock` with mode `0660` (`root:kaliwebos`).
- All messages are length/newline-delimited JSON-RPC requests checked against a strict command allowlist and regex/type argument validators. Every subprocess invocation uses `subprocess.exec` (`shell=False`) with sanitized environment variables.

## 3. Resource Budget (2 vCPU / 2 GB RAM / 20 GB Disk)
- Single FastAPI worker (`--workers 1`) avoids multi-process Python memory duplication (~60-90 MB RSS target).
- SQLite in WAL mode eliminates PostgreSQL/Redis RAM overhead.
- Monitoring loop ticks every 4 seconds (configurable 3 to 5s) only while clients are connected or for light ring-buffer retention.
- Max 2 concurrent PTY sessions by default, with idle timeout cleanup.
- Docker daemon remains stopped/disabled unless explicitly enabled by an admin.
- Static SvelteKit bundle compressed and served directly by Caddy.

## 4. API & Security Design
- REST endpoints versioned under `/api/v1`.
- Authentication via Argon2id password hash + random 256-bit session token stored in `HttpOnly`, `SameSite=Lax`, `Secure` (over HTTPS) cookie, paired with double-submit / header CSRF validation for state-changing requests.
- WebSocket endpoints validate session cookie and origin before upgrading.
