#!/usr/bin/env python3
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

# Path to the shared history file written by clipboard.py watch
HISTORY_PATH = Path.home() / ".local/share/clipboard/history.json"
# Fallback text shown when history is empty
DEFAULT_TEXT = "Clipboard"


def load_history(path: Path) -> list[str]:
    # Load clipboard history; return empty list if file is missing or corrupt
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return [str(item) for item in data if isinstance(item, str)]
    except json.JSONDecodeError:
        pass
    return []


def main() -> int:
    # Waybar indicator: show the latest clipboard entry (truncated to 30 chars)
    history = load_history(HISTORY_PATH)
    if not history:
        output = {"text": DEFAULT_TEXT, "tooltip": "Clipboard history is empty", "class": "clipboard"}
    else:
        latest = history[0].replace("\n", " ")
        output = {
            "text": f"📋 {latest[:30]}",
            "tooltip": latest,
            "class": "clipboard",
        }
    print(json.dumps(output, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
