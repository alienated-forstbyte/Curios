#!/usr/bin/env python3
"""Waybar custom module that rotates the live services from services.json."""

from __future__ import annotations

import argparse
import json
import os
import shlex
import subprocess
from pathlib import Path

from rotating_waybar_lib.render import waybar_window
from rotating_waybar_lib.services import load_service_defs, resolve_services
from rotating_waybar_lib.state import move_index, read_index, write_index


PROJECT_DIR = Path(__file__).resolve().parents[1]
DEFAULT_SERVICES = PROJECT_DIR / "services.json"
STATE_DIR = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state"))
DEFAULT_STATE = STATE_DIR / "rotating-waybar" / "state.json"


def run_command(command: str) -> int:
    """Run a configured action command for the currently selected service."""
    if not command.strip():
        return 0
    return subprocess.Popen(command, shell=True).wait()


def refresh_waybar(signal_number: int | None) -> None:
    """Ask Waybar to redraw this module immediately after state changes."""
    if signal_number is None:
        return
    subprocess.run(
        ["pkill", f"-RTMIN+{signal_number}", "waybar"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )


def fail(message: str) -> None:
    """Return an error payload Waybar can display instead of crashing silently."""
    print(json.dumps({"text": "!", "tooltip": message, "class": "error"}))
    raise SystemExit(1)


def parse_args() -> argparse.Namespace:
    """Define the small command interface used by Waybar click handlers."""
    parser = argparse.ArgumentParser(description="Rotating Waybar service module")
    parser.add_argument(
        "action",
        nargs="?",
        choices=("show", "show-left", "show-right", "next", "prev", "run", "run-middle", "set"),
        default="show",
    )
    parser.add_argument("--services", type=Path, default=DEFAULT_SERVICES)
    parser.add_argument("--state", type=Path, default=DEFAULT_STATE)
    parser.add_argument(
        "--window-size",
        type=int,
        default=3,
        help="How many services to show together in Waybar",
    )
    parser.add_argument("--index", type=int, help="Index to use with the set action")
    parser.add_argument(
        "--refresh-signal",
        type=int,
        help="Send SIGRTMIN+n to Waybar after changing state",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.action == "show-left":
        print(json.dumps({"text": "◀", "tooltip": "Previous service", "class": "rotating-arrow"}, ensure_ascii=False))
        return 0

    if args.action == "show-right":
        print(json.dumps({"text": "▶", "tooltip": "Next service", "class": "rotating-arrow"}, ensure_ascii=False))
        return 0

    try:
        service_defs = load_service_defs(args.services)
        services = resolve_services(service_defs)
    except ValueError as exc:
        fail(str(exc))

    if not services:
        fail("No services configured")

    current = read_index(args.state, len(services))

    # Click/scroll handlers only move the saved start index.
    if args.action == "next":
        write_index(args.state, move_index(current, len(services), 1))
        refresh_waybar(args.refresh_signal)
        return 0

    if args.action == "prev":
        write_index(args.state, move_index(current, len(services), -1))
        refresh_waybar(args.refresh_signal)
        return 0

    if args.action == "set":
        if args.index is None:
            fail("--index is required with set")
        write_index(args.state, args.index % len(services))
        refresh_waybar(args.refresh_signal)
        return 0

    if args.action == "run":
        command = str(services[current].get("command", ""))
        result = run_command(command)
        refresh_waybar(args.refresh_signal)
        return result

    if args.action == "run-middle":
        # For a carousel, run the command of the middle visible service
        middle_offset = args.window_size // 2
        middle_index = (current + middle_offset) % len(services)
        command = str(services[middle_index].get("command", ""))
        result = run_command(command)
        refresh_waybar(args.refresh_signal)
        return result

    print(waybar_window(services, current, max(args.window_size, 1)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
