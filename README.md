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
│  ┌──────────────────────────────────────────────────┐   │
│  │ custom/rotating module (waybar-discover.py)       │   │
│  │  - polls every 10s                                │   │
│  │  - reads state.json for active plugin index       │   │
│  │  - sends commands via Unix socket or docker exec  │   │
│  └────────────┬─────────────────────────────────────┘   │
└───────────────┼─────────────────────────────────────────┘
                │
    ┌───────────┴───────────┐
    │                       │
┌───▼────────────┐  ┌──────▼───────────┐
│ network-waybar │  │ utility-waybar   │
│ (container)    │  │ (container)      │
│                │  │                  │
│ waybar-daemon  │  │ waybar-daemon    │
│ (Unix socket)  │  │ (Unix socket)    │
│                │  │                  │
│ rotating_waybar│  │ rotating_waybar  │
│ .py (CLI)     │  │ .py (CLI)        │
└────────────────┘  └──────────────────┘
```

- **`waybar-discover.py`** runs on the host (not in a container). It scans running containers labeled `waybar.module`, rotates between them, and communicates with each via a Unix domain socket (or falls back to `docker exec`).
- **`waybar-daemon.py`** runs inside each container. It caches service data in a background thread and responds to commands over a Unix socket, so Waybar queries never block on slow service resolution.
- **`rotating_waybar.py`** is the CLI entry point. It reads `services.json` definitions, resolves live values (clock, memory, battery, subprocess commands), and outputs Waybar JSON.
- **`items.json`** defines the static labels/icons/commands used by the popup launcher.
- **`rotating_waybar_lib/`** is a shared Python library providing services resolution, state persistence, and Pango rendering.

### Two deployment modes

1. **Containerized** (default): Each module runs in a Podman/Docker container with `waybar.module` labels. `waybar-discover.py` auto-discovers them on the host.
2. **Direct**: Point Waybar's `exec` at `rotating_waybar.py` directly and configure click handlers for `next`/`prev`/`run` actions. No containers needed.

### Clipboard module

The `clipboard/` module works independently:
- **`clipboard.py watch`** (run as a systemd user service) polls `wl-paste` every 500ms and appends new entries to a JSON history file.
- **`waybar.py`** is called by Waybar to display the latest clipboard entry inline.
- **`clipboard.service`** wires it up as a systemd user unit.
