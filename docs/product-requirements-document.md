# Product Requirements Document (PRD) - KaliWebOS

## Vision
Give security practitioners and Linux administrators direct, low-overhead browser access to manage headless Kali Linux nodes without needing full desktop environments (X11/VNC) or extra heavy monitoring agents.

## Target Users
- **Administrator (`admin`)**: Full system control, user provisioning, package/service management, terminal access, settings.
- **Operator (`operator`)**: Monitoring, terminal, tools, files, network diagnostics, process control, Docker labs (no user/security policy changes).
- **Viewer (`viewer`)**: Read-only visibility into telemetry, service states, network config, and audit logs.

## Core Experience
1. Fast sign-in or first-boot admin creation.
2. Immediate system health glance on the Dashboard (CPU, memory pressure, disk capacity, network throughput, active alerts).
3. Direct navigation between Terminal, Tools Center, File Manager, Process/Service control, Network Center, Package Manager, optional Docker Labs, Activity Logs, and Settings.
4. Responsive layouts for desktop workstations, tablets, and mobile emergency triage.

## Out of Scope
- AI assistants or LLM integrations.
- Emulated shells or simulated/mock system telemetry.
- Multi-node clustering or external database servers.
