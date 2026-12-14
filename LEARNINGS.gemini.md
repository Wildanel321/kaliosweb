# KaliWebOS Learning Log

Immutable timestamped log of PRAR (Perceive, Reason, Act, Refine) cycles for KaliWebOS.

## 2026-12-14 - Project Initiation & Architecture Alignment
- **Perceive**: User requested KaliWebOS, a full-featured web management platform for real headless Kali Linux constrained to 2 vCPU, 2 GB RAM, and 20 GB disk. No pre-existing files in workspace `i:\kaliosweb`. Local environment has Python 3.14, Node.js 24, `uv`, and WSL2 `kali-linux` (2026.3 Rolling) available for Linux verification.
- **Reason**: Chose Option A (Unix socket privileged helper daemon `kaliwebos-helper` with strict JSON-RPC allowlist) over `sudoers` shell wrappers to eliminate shell-injection surfaces and isolate root privileges cleanly from the unprivileged `kaliwebos` FastAPI user.
- **Act**: Beginning sequential 12-stage implementation starting with Stage 1 (Project Foundation, Documentation, and Skeleton).
- **Refine**: Pending Stage 1 verification tests.
