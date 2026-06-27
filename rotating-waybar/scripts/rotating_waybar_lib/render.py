from __future__ import annotations

import html
import json
from typing import Any


def visible_items(
    items: list[dict[str, Any]],
    start_index: int,
    window_size: int,
) -> list[dict[str, Any]]:
    """Return a wrapped slice, keeping the rotating row continuous."""
    if not items:
        return []
    window_size = min(window_size, len(items))
    return [items[(start_index + offset) % len(items)] for offset in range(window_size)]


def render_button(item: dict[str, Any]) -> str:
    """Render one service as a colored Pango span inside the Waybar label."""
    text = html.escape(str(item.get("text", "")).strip())
    background = html.escape(str(item.get("background", "#2a3138")))
    foreground = html.escape(str(item.get("foreground", "#e8edf2")))
    return (
        f"<span foreground='{foreground}' background='{background}'>"
        f"  {text}  "
        "</span>"
    )


def waybar_window(items: list[dict[str, Any]], start_index: int, window_size: int) -> str:
    """Build the final Waybar JSON payload for the visible rotating services."""
    window = visible_items(items, start_index, min(window_size, len(items)))
    content = " | ".join(render_button(item) for item in window)
    text = content

    tooltip = "\n".join(str(item.get("tooltip", item.get("text", ""))) for item in window)
    output = {
        "text": text,
        "tooltip": tooltip,
        "class": "rotating-window",
        "alt": "rotating-window",
    }
    return json.dumps(output, ensure_ascii=False)
