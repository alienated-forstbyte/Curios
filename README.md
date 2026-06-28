# curio

Personal collection of Waybar modules and utilities.

## Modules

| Module | Description |
|--------|-------------|
| [`clipboard/`](clipboard/) | Clipboard history daemon with a Waybar indicator |
| [`network-waybar/`](network-waybar/) | Rotating Waybar module for Wi-Fi, Bluetooth & Tailscale status |
| [`utility-waybar/`](utility-waybar/) | Rotating Waybar module for clock, memory, battery, clipboard & terminal launcher |

Each module is a self-contained drop-in folder. See its README for setup.

## Architecture

The rotating Waybar modules (`network-waybar` and `utility-waybar`) share a common design:

```
┌─────────────────────────────────────────────────────────┐
│                   Waybar                                 │
│  ┌──────────────────────────┐ ┌──────────────────────┐  │
│  │ custom/network           │ │ custom/utility       │  │
│  │  - polls every 10s      │ │  - polls every 10s   │  │
│  │  - runs rotating_waybar │ │  - runs rotating_wayb│  │
│  │    .py directly          │ │    ar.py directly     │  │
│  └──────────────────────────┘ └──────────────────────┘  │
└───────────────┬────────────────────┬────────────────────┘
                │                    │
                ▼                    ▼
       network-waybar/        utility-waybar/
       (scripts + JSON)       (scripts + JSON)
```

- **`rotating_waybar.py`** is the CLI entry point. It reads `services.json` definitions, resolves live values (clock, memory, battery, subprocess commands), and outputs Waybar JSON. Runs briefly each poll cycle and exits — zero persistent memory.
- **`items.json`** defines the static labels/icons/commands used by the popup launcher.
- **`rotating_waybar_lib/`** is a shared Python library providing services resolution, state persistence, and Pango rendering.
- **`waybar-discover.py`** and **`waybar-daemon.py`** are for the containerized setup only (see the `containerized` git branch).

### Two deployment modes

1. **Direct** (current on `decontainerized`): Waybar calls `rotating_waybar.py` directly. No containers, no daemons, no Docker.
2. **Containerized** (on the `containerized` branch): Each module runs in a Podman/Docker container with a persistent Unix socket daemon. `waybar-discover.py` auto-discovers containers and aggregates them.

### Clipboard module

The `clipboard/` module works independently:
- **`clipboard.py watch`** (run as a systemd user service) polls `wl-paste` every 500ms and appends new entries to a JSON history file.
- **`waybar.py`** is called by Waybar to display the latest clipboard entry inline.
- **`clipboard.service`** wires it up as a systemd user unit.
