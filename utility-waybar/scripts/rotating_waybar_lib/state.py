from __future__ import annotations

import json
from pathlib import Path


def read_index(path: Path, item_count: int) -> int:
    """Load the saved starting index, falling back to the first service."""
    if item_count <= 0:
        return 0
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return 0
    return int(data.get("index", 0)) % item_count


def write_index(path: Path, index: int) -> None:
    """Persist the starting index so clicks survive between Waybar refreshes."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"index": index}), encoding="utf-8")


def move_index(current: int, item_count: int, step: int) -> int:
    """Move through the services and wrap around when reaching either end."""
    if item_count <= 0:
        return 0
    return (current + step) % item_count
