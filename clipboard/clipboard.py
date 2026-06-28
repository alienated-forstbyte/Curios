#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import shlex
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Iterable

# Path to persistent history file (shared with the Waybar indicator script)
DEFAULT_HISTORY = Path.home() / ".local/share/clipboard/history.json"
# Maximum number of clipboard entries to keep in history
MAX_HISTORY = 80
# Launcher commands to try when showing the interactive picker (in order of preference)
MENU_COMMANDS = ["wofi", "rofi", "dmenu"]


def get_clipboard_paste_command() -> list[str]:
    # Check for Wayland (wl-paste) first, then fall back to X11 (xclip)
    # --no-newline avoids trailing newlines that would produce spurious history entries
    if shutil.which("wl-paste"):
        return ["wl-paste", "--no-newline"]
    if shutil.which("xclip"):
        return ["xclip", "-selection", "clipboard", "-o"]
    raise FileNotFoundError("No clipboard paste command found: install wl-paste or xclip")


def get_clipboard_copy_command() -> list[str]:
    if shutil.which("wl-copy"):
        return ["wl-copy", "--no-newline"]
    if shutil.which("xclip"):
        return ["xclip", "-selection", "clipboard"]
    raise FileNotFoundError("No clipboard copy command found: install wl-copy or xclip")


def run_command(command: list[str], text: str | None = None) -> str:
    # Generic helper: pipe optional stdin into a command and capture stdout
    result = subprocess.run(
        command,
        input=text,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    return result.stdout


def read_clipboard() -> str:
    # Read whatever text is currently on the system clipboard
    command = get_clipboard_paste_command()
    return run_command(command).rstrip("\n")


def write_clipboard(text: str) -> None:
    # Set the system clipboard to the given text
    command = get_clipboard_copy_command()
    subprocess.run(command, input=text, text=True, check=False)


def load_history(path: Path) -> list[str]:
    # Load the clipboard history JSON file, return empty list if missing or corrupt
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return [str(item) for item in data if isinstance(item, str)]
    except json.JSONDecodeError:
        pass
    return []


def save_history(path: Path, history: list[str]) -> None:
    # Persist clipboard history as a JSON array (newest first)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(history, ensure_ascii=False, indent=2), encoding="utf-8")


def add_history_item(path: Path, text: str, max_items: int = MAX_HISTORY) -> list[str]:
    # Insert a new clipboard entry at the front, deduplicate, and enforce size limit
    text = text.rstrip("\n")
    if not text:
        return load_history(path)
    history = load_history(path)
    # Don't add a duplicate of the most recent entry
    if history and history[0] == text:
        return history
    # Prepend new item, remove any older duplicates
    history = [text] + [item for item in history if item != text]
    history = history[:max_items]
    save_history(path, history)
    return history


def format_menu_items(history: Iterable[str]) -> list[str]:
    # Flatten multi-line clipboard entries into single lines for the menu launcher
    return [item.replace("\n", " ") for item in history]


def pick_item(menu_lines: Iterable[str]) -> str | None:
    # Show an interactive picker using the first available launcher (wofi/rofi/dmenu)
    for launcher in MENU_COMMANDS:
        if shutil.which(launcher):
            if launcher == "wofi":
                cmd = ["wofi", "--dmenu", "--prompt", "clipboard"]
            elif launcher == "rofi":
                cmd = ["rofi", "-dmenu", "-p", "clipboard"]
            else:
                cmd = ["dmenu", "-p", "clipboard"]
            proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
            stdout, _ = proc.communicate("\n".join(menu_lines))
            return stdout.strip() if stdout else None
    return None


def print_history(history: list[str]) -> None:
    # Print numbered history entries (used by the 'list' command)
    for index, item in enumerate(history, start=1):
        short = item.replace("\n", " ")
        print(f"{index}: {short}")


def watch_clipboard(path: Path, max_items: int, interval: float = 0.5) -> None:
    # Background loop: poll the clipboard every 500ms and save new entries
    last_value = read_clipboard()
    add_history_item(path, last_value, max_items)
    while True:
        try:
            time.sleep(interval)
            current = read_clipboard()
            if current and current != last_value:
                add_history_item(path, current, max_items)
                last_value = current
        except KeyboardInterrupt:
            break
        except Exception:
            continue


def main() -> int:
    parser = argparse.ArgumentParser(description="Simple clipboard history manager")
    parser.add_argument("command", nargs="?", choices=["watch", "show", "paste", "copy", "clear", "list"], default="show")
    parser.add_argument("--history", type=Path, default=DEFAULT_HISTORY)
    parser.add_argument("--max-items", type=int, default=MAX_HISTORY)
    parser.add_argument("--menu", action="store_true")
    parser.add_argument("--index", type=int)
    parser.add_argument("--text", type=str)
    args = parser.parse_args()

    if args.command == "watch":
        watch_clipboard(args.history, args.max_items)
        return 0

    history = load_history(args.history)

    if args.command == "clear":
        save_history(args.history, [])
        return 0

    if args.command == "list":
        print_history(history)
        return 0

    if args.command == "copy":
        if args.text is None:
            print("--text is required for copy", file=sys.stderr)
            return 1
        write_clipboard(args.text)
        add_history_item(args.history, args.text, args.max_items)
        return 0

    if args.command == "paste":
        if args.index is None:
            print("--index is required for paste", file=sys.stderr)
            return 1
        if not history:
            print("Clipboard history is empty", file=sys.stderr)
            return 1
        if args.index < 1 or args.index > len(history):
            print("Index out of range", file=sys.stderr)
            return 1
        write_clipboard(history[args.index - 1])
        return 0

    if args.command == "show":
        if args.menu:
            items = format_menu_items(history)
            choice = pick_item(items)
            if choice:
                selected = history[items.index(choice)]
                write_clipboard(selected)
                add_history_item(args.history, selected, args.max_items)
            return 0
        print_history(history)
        return 0

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
