# KaliWebOS Design Direction

## Design Read
Reading this as: Web control-plane for Kali Linux operators and system administrators, in a Tactical Terminal Console style, dial ENERGY 1 / RHYTHM 2 / MOTION 1.

## Dial Rationale
- **ENERGY 1**: Operational clarity over marketing spectacle. Operators need accurate telemetry, legible logs, and unambiguous destructive actions.
- **RHYTHM 2**: Structured sidebar navigation paired with varied operational layouts per screen (KPI strip + live chart on Dashboard; split workspace on Terminal; dense filterable tables on Process/Package views).
- **MOTION 1**: Immediate state transitions on hover, focus, and drawer toggles only. No decorative loops or continuous pulsing dots, respecting `prefers-reduced-motion`.

## Color Palette (WCAG AA Verified)
- **Base Canvas**: `#0B0F14` (matte slate-obsidian)
- **Elevated Surface**: `#121821` (panels, cards, sidebar)
- **Muted Surface / Hover**: `#192230`
- **Border Hairline**: `#263244`
- **Primary Text**: `#E6EDF3` (16.27:1 on `#0B0F14`)
- **Secondary Text**: `#9FB0C3` (8.04:1 on `#121821`)
- **Primary Accent**: `#22D3EE` (Signal Cyan; 10.63:1 on `#0B0F14`) used strictly for active navigation markers, primary submit CTAs, and focus rings.
- **Semantic Status Colors** (paired with text/icon labels, never color alone):
  - Active / Healthy: `#10B981`
  - Warning / Resource Threshold: `#F59E0B`
  - Critical / Destructive: `#EF4444`

## Typography
- **UI & Navigation**: `IBM Plex Sans`, system-ui, sans-serif (clean technical legibility).
- **Operational Data**: `JetBrains Mono`, ui-monospace, monospace (reserved strictly for terminal output, PIDs, IP addresses, paths, systemd unit names, and log lines).

## Identity Motif & Visual Discipline
- Crisp 1px borders (`#263244`) with flat surfaces and minimal radius (`6px` cards/inputs, `4px` badges/buttons) instead of pill-shaped chrome or heavy drop shadows.
- Monogram `KW` paired with `KaliWebOS` wordmark in sidebar header.
- Zero decorative emoji, zero fake telemetry, zero placeholder buttons. Every data view provides explicit Loading, Empty, and Error states.
