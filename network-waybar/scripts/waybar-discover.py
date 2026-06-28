#!/usr/bin/env python3
"""Waybar discovery module.

Scans for running containers with label 'waybar.module' and
aggregates ALL of them into one combined display with
navigation arrows. Only the active plugin rotates on scroll.

Usage (called by Waybar or directly):
  waybar-discover.py                   # show combined status from all plugins
  waybar-discover.py next              # focus next plugin
  waybar-discover.py prev              # focus previous plugin
  waybar-discover.py plugin-next       # rotate active plugin (scroll up)
  waybar-discover.py plugin-prev       # rotate active plugin (scroll down)
  waybar-discover.py run               # run middle command from active plugin
  waybar-discover.py popup             # show active plugin's popup
"""

from __future__ import annotations

import json
import os
import socket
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


def daemon_socket_path(module: str) -> Path:
    # Each module has its own named socket directory under the daemon state dir
    return STATE_DIR / "waybar-daemon" / module / "daemon.sock"


def socket_send(module: str, command: dict) -> dict | None:
    # Send a JSON command to the module's Unix socket and return the response
    sock_path = daemon_socket_path(module)
    if not sock_path.exists():
        return None
    try:
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        sock.settimeout(3)
        sock.connect(str(sock_path))
        sock.sendall(json.dumps(command).encode())
        response = sock.recv(65536)
        sock.close()
        if response:
            return json.loads(response.decode())
    except (FileNotFoundError, ConnectionRefusedError, OSError, socket.timeout,
            json.JSONDecodeError):
        pass
    return None


def container_exec(container_id: str, args: list[str]) -> str | None:
    # Fallback: run a command inside a container via docker/podman exec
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


def exec_status(container_id: str, module: str) -> dict | None:
    # Try fast socket IPC first, fall back to docker exec if the socket is unavailable
    resp = socket_send(module, {"action": "status", "window_size": 1})
    if resp and "error" not in resp:
        return resp
    output = container_exec(container_id, ["/app/scripts/waybar-plugin", "status"])
    if output:
        try:
            return json.loads(output)
        except json.JSONDecodeError:
            pass
    return None


def exec_action(container_id: str, module: str, action: str) -> bool:
    resp = socket_send(module, {"action": action, "window_size": 1})
    if resp and "error" not in resp:
        return True
    return container_exec(container_id, ["/app/scripts/waybar-plugin", action]) is not None


def exec_get_command(container_id: str, module: str) -> str | None:
    resp = socket_send(module, {"action": "get-command-middle", "window_size": 1})
    if resp and "command" in resp:
        return resp["command"]
    return container_exec(container_id, ["/app/scripts/waybar-plugin", "get-command-middle"])


def refresh_waybar() -> None:
    subprocess.run(
        ["pkill", f"-RTMIN+{REFRESH_SIGNAL}", "waybar"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False,
    )


def fail(message: str) -> None:
    print(json.dumps({"text": "!", "tooltip": message, "class": "error"}))
    sys.exit(1)


def html_escape(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def main() -> int:
    plugins = find_plugins()

    if not plugins:
        # No containers running — show ∅ so Waybar doesn't break
        print(json.dumps({"text": "∅", "tooltip": "No waybar plugins running", "class": "error"}))
        return 0

    action = sys.argv[1] if len(sys.argv) > 1 else "status"

    active = read_state(len(plugins))

    if action == "status":
        # Build a combined display with all plugins side by side
        # Highlight the active one with brighter navigation arrows
        parts = []
        tooltips = []
        for i, plugin in enumerate(plugins):
            data = exec_status(plugin["id"], plugin["module"])
            if not data:
                parts.append(f"<span class='error'>{plugin['module']}?</span>")
                continue

            text = data.get("text", "")
            tooltip = data.get("tooltip", "")

            if i == active:
                left = "<span foreground='#8a9bb0'> ◀ </span>"
                right = "<span foreground='#8a9bb0'> ▶ </span>"
            else:
                left = "<span foreground='#3a4450'> ◀ </span>"
                right = "<span foreground='#3a4450'> ▶ </span>"

            parts.append(f"{left}{text}{right}")
            if tooltip:
                tooltips.append(f"[{plugin['module']}] {tooltip}")

        if not parts:
            fail("All plugins unreachable")

        print(json.dumps({
            "text": "  ".join(parts),
            "tooltip": "\n".join(tooltips),
            "class": "rotating-window",
            "alt": "rotating-window",
        }, ensure_ascii=False))
        return 0

    # Switch which plugin is active (scroll up/down)
    if action == "next":
        write_state((active + 1) % len(plugins))
        refresh_waybar()
        return 0

    if action == "prev":
        write_state((active - 1) % len(plugins))
        refresh_waybar()
        return 0

    # Navigate services within the active plugin (left/right click)
    if action == "plugin-next":
        exec_action(plugins[active]["id"], plugins[active]["module"], "next")
        refresh_waybar()
        return 0

    if action == "plugin-prev":
        exec_action(plugins[active]["id"], plugins[active]["module"], "prev")
        refresh_waybar()
        return 0

    # Middle click: run the middle command from the active plugin
    if action == "run":
        cmd = exec_get_command(plugins[active]["id"], plugins[active]["module"])
        if cmd:
            subprocess.Popen(cmd, shell=True)
        return 0

    # Back click: show the popup picker for the active plugin
    if action == "popup":
        exec_action(plugins[active]["id"], plugins[active]["module"], "popup")
        return 0

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
