# KaliWebOS Implementation Backlog

- [x] Stage 0: Architecture & Design Approval (Option A Helper Daemon + Tactical Console UI)
- [x] Stage 1: Project Foundation (repo layout, docs, backend/helper/frontend skeletons, tests)
- [x] Stage 2: Authentication & Security (Argon2id, sessions, CSRF, RBAC, audit, setup wizard)
- [x] Stage 3: Dashboard Monitoring (`psutil`, 3-5s WS stream, resource warnings, charts)
- [x] Stage 4: Web Terminal (native PTY manager, max 2 sessions, `xterm.js` multi-tab)
- [x] Stage 5: Tools Center (Kali tool detection, categories, APT install/remove)
- [x] Stage 6: File Manager (safe roots, traversal guard, upload/download/rename/delete)
- [ ] Stage 7: Process & Service Manager (`psutil` processes + `systemd` control)
- [x] Stage 8: Network Center (interfaces, routes, DNS, sockets, diagnostics)
- [x] Stage 9: Package Manager (APT search, update, install, remove, streaming logs)
- [x] Stage 10: Docker Labs (optional engine status, container/image operations)
- [ ] Stage 11: Installer & Deployment (`install.sh`, `update.sh`, `uninstall.sh`, systemd, Caddy, swap)
- [ ] Stage 12: Testing, Debugging, Optimization & Documentation
