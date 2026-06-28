#!/usr/bin/env python3
"""Long-lived daemon for fast waybar command handling.

Pre-imports modules, caches service results in a background
thread, and handles commands via Unix domain socket.
Requests never block on service resolution.
"""

from __future__ import annotations

import json
import os
import socket
import threading
import time
from pathlib import Path

from rotating_waybar_lib.render import waybar_window
from rotating_waybar_lib.services import load_service_defs, resolve_services
from rotating_waybar_lib.state import move_index, read_index, write_index

# Resolve paths relative to the project root (parent of scripts/)
PROJECT_DIR = Path(__file__).resolve().parents[1]
SERVICES_FILE = PROJECT_DIR / "services.json"
STATE_FILE = PROJECT_DIR / "state.json"
# Unix domain socket for fast IPC with the host-side waybar-discover.py
SOCKET_DIR = Path("/tmp/waybar-daemon")
SOCKET_PATH = SOCKET_DIR / "daemon.sock"
# How often (seconds) to refresh cached service data in the background
CACHE_TTL = int(os.environ.get("CACHE_TTL", "5"))

# Shared cache refreshed by a daemon thread so Waybar reads never block on I/O
_cache: dict = {"services": [], "timestamp": 0.0, "ready": threading.Event()}
_cache_lock = threading.Lock()


def _refresh() -> None:
    # Reload service definitions from disk and resolve live values
    try:
        service_defs = load_service_defs(SERVICES_FILE)
        services = resolve_services(service_defs)
        with _cache_lock:
            _cache["services"] = services
            _cache["timestamp"] = time.time()
            _cache["ready"].set()  # Signal that initial load has completed
    except Exception:
        pass


def get_services() -> list[dict]:
    # Block until the first successful refresh (up to 30s), then return cached data
    _cache["ready"].wait(timeout=30)
    with _cache_lock:
        return _cache["services"]


def background_refresh() -> None:
    # Daemon thread: do an initial refresh then poll every CACHE_TTL seconds
    _refresh()
    while True:
        time.sleep(CACHE_TTL)
        _refresh()


def handle_command(command: dict) -> dict:
    # Route incoming socket commands to the appropriate action
    action = command.get("action", "status")
    window_size = command.get("window_size", 1)

    services = get_services()
    if not services:
        return {"error": "No services available"}

    current = read_index(STATE_FILE, len(services))

    # Navigation: persist new index so it survives restarts
    if action == "next":
        write_index(STATE_FILE, move_index(current, len(services), 1))
        return {"success": True}

    if action == "prev":
        write_index(STATE_FILE, move_index(current, len(services), -1))
        return {"success": True}

    # Return the launch command for the current (or middle) service
    if action == "get-command":
        return {"command": str(services[current].get("command", ""))}

    if action == "get-command-middle":
        mid = window_size // 2
        idx = (current + mid) % len(services)
        return {"command": str(services[idx].get("command", ""))}

    if action == "refresh":
        return {"success": True}

    # Default status: render the visible window as Waybar JSON
    result = waybar_window(services, current, max(window_size, 1))
    return json.loads(result) if isinstance(result, str) else result


def handle_connection(conn: socket.socket) -> None:
    # Read one JSON command from the socket, process it, and send back the response
    try:
        data = conn.recv(65536)
        if not data:
            return
        command = json.loads(data.decode())
        response = handle_command(command)
        conn.sendall(json.dumps(response).encode())
    except Exception as e:
        try:
            conn.sendall(json.dumps({"error": str(e)}).encode())
        except Exception:
            pass
    finally:
        conn.close()


def main() -> None:
    # Set up the Unix domain socket server
    SOCKET_DIR.mkdir(parents=True, exist_ok=True)
    if SOCKET_PATH.exists():
        SOCKET_PATH.unlink()

    server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    server.bind(str(SOCKET_PATH))
    server.listen(10)
    # Allow the host-side discover script to connect regardless of UID
    os.chmod(str(SOCKET_PATH), 0o777)

    # Start the background cache refresher
    bg = threading.Thread(target=background_refresh, daemon=True)
    bg.start()

    # Accept connections indefinitely, handling each in a new daemon thread
    while True:
        conn, _ = server.accept()
        t = threading.Thread(target=handle_connection, args=(conn,), daemon=True)
        t.start()


if __name__ == "__main__":
    main()
