#!/usr/bin/env python3
"""Waybar discovery module.

Scans for running containers with label 'waybar.module' and
dispatches to the active one. Works with docker and podman.

Usage (called by Waybar or directly):
  waybar-discover.py                   # show current plugin status
  waybar-discover.py next              # scroll/next: switch to next plugin
  waybar-discover.py prev              # scroll/prev: switch to previous plugin
  waybar-discover.py plugin-next       # left click: next service within plugin
  waybar-discover.py plugin-prev       # right click: prev service within plugin
  waybar-discover.py run               # middle click: run current item
  waybar-discover.py popup             # show active plugin's popup
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

# State path shared between all waybar-discover instances (index of the active plugin)
STATE_DIR = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state"))
STATE_FILE = STATE_DIR / "waybar-discover" / "state.json"
# SIGRTMIN+n signal sent to Waybar to trigger an immediate redraw
REFRESH_SIGNAL = int(os.environ.get("WAYBAR_REFRESH_SIGNAL", "8"))


def container_cmd() -> str | None:
    # Prefer podman over docker if both are available
    for cmd in ("docker", "podman"):
        if shutil.which(cmd):
            return cmd
    return None


def find_plugins() -> list[dict[str, str]]:
    # Scan running containers for the waybar.module label and return their IDs + module names
    cmd = container_cmd()
    if not cmd:
        return []
    try:
        result = subprocess.run(
            [cmd, "ps",
             "--filter", "label=waybar.module",
             "--format", "{{.ID}}\t{{.Label \"waybar.module\"}}"],
            capture_output=True, text=True, check=False, timeout=5,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return []
    if result.returncode != 0:
        return []

    plugins = []
    for line in result.stdout.strip().splitlines():
        if not line.strip():
            continue
        parts = line.split("\t", 1)
        if len(parts) == 2:
            plugins.append({"id": parts[0], "module": parts[1]})
    return plugins


def read_state(item_count: int) -> int:
    if item_count <= 0:
        return 0
    try:
        data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        return int(data.get("index", 0)) % item_count
    except (FileNotFoundError, json.JSONDecodeError, ValueError):
        return 0


def write_state(index: int) -> None:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps({"index": index}), encoding="utf-8")


def container_exec(container_id: str, args: list[str]) -> str | None:
    # Run a command inside a container via docker/podman exec and return its stdout
    cmd = container_cmd()
    if not cmd:
        return None
    try:
        result = subprocess.run(
            [cmd, "exec", container_id] + args,
            capture_output=True, text=True, check=False, timeout=10,
        )
        if result.returncode == 0 and result.stdout.strip():
            return result.stdout.strip()
    except (subprocess.TimeoutExpired, FileNotFoundError):
        pass
    return None


def exec_status(container_id: str) -> str | None:
    # Get the current Waybar JSON output from the plugin container
    return container_exec(container_id, ["/app/scripts/waybar-plugin", "status"])


def exec_action(container_id: str, action: str) -> bool:
    # Trigger a navigation or command action inside the container (next/prev/run/popup)
    return container_exec(container_id, ["/app/scripts/waybar-plugin", action]) is not None


def refresh_waybar() -> None:
    subprocess.run(
        ["pkill", f"-RTMIN+{REFRESH_SIGNAL}", "waybar"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False,
    )


def fail(message: str) -> None:
    print(json.dumps({"text": "!", "tooltip": message, "class": "error"}))
    sys.exit(1)


def main() -> int:
    plugins = find_plugins()

    if not plugins:
        # No containers are running — show a placeholder so Waybar doesn't break
        print(json.dumps({"text": "∅", "tooltip": "No waybar plugins running", "class": "error"}))
        return 0

    action = sys.argv[1] if len(sys.argv) > 1 else "status"

    # Each scroll rotates between plugins; each left/right click rotates within the active plugin
    current = read_state(len(plugins))
    plugin = plugins[current]

    if action == "status":
        # Get the Waybar JSON from the currently active plugin and forward it
        output = exec_status(plugin["id"])
        if output:
            print(output)
        else:
            fail(f"Plugin {plugin['module']} unreachable")
        return 0

    # Switch which plugin is active (scroll up/down)
    if action == "next":
        write_state((current + 1) % len(plugins))
        refresh_waybar()
        return 0

    if action == "prev":
        write_state((current - 1) % len(plugins))
        refresh_waybar()
        return 0

    # Navigate services within the active plugin (left/right click)
    if action == "plugin-next":
        exec_action(plugin["id"], "next")
        refresh_waybar()
        return 0

    if action == "plugin-prev":
        exec_action(plugin["id"], "prev")
        refresh_waybar()
        return 0

    # Middle click: run the command of the middle service in the active plugin
    if action == "run":
        cmd = container_exec(plugin["id"], ["/app/scripts/waybar-plugin", "get-command-middle"])
        if cmd:
            subprocess.Popen(cmd, shell=True)
        return 0

    # Back click: open the popup picker for the active plugin
    if action == "popup":
        exec_action(plugin["id"], "popup")
        return 0

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
