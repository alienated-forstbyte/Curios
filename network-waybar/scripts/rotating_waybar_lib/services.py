from __future__ import annotations

import json
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Any

DEFAULT_CLIPBOARD_HISTORY = Path.home() / ".local/share/clipboard/history.json"


def is_clipboard_history_item(text: str) -> bool:
    # Filter out stderr noise and tool output that isn't meaningful clipboard content
    normalized = text.strip()
    if not normalized:
        return False

    lower_text = normalized.lower()
    suspicious = [
        "gtk-warning",
        "failed to set text",
        "permission denied",
        "traceback",
        "timeoutexpired",
        "sh: line",
        "pkill waybar",
        "waybar &",
    ]
    if any(token in lower_text for token in suspicious):
        return False

    # Very long multi-line blocks are usually dumps, not real clipboard content
    if normalized.count("\n") > 8:
        return False

    return True


def clipboard_type_icon(text: str) -> str:
    # Pick a Nerd Font icon based on the type of content in the clipboard entry
    import re
    t = text.strip()
    if re.match(r'^https?://', t):
        return ""  # link
    if re.match(r'^/', t) or t.startswith('~'):
        return ""  # path
    if t.startswith("<") and ">" in t:
        return ""  # HTML tag
    if re.match(r'^[\w/.\-]+\b', t) and ' ' in t:
        return ""  # shell command
    return ""  # default clipboard


def summarize_clipboard_text(text: str, max_length: int = 50) -> str:
    clean = text.replace("\n", " ").strip()
    if len(clean) > max_length:
        return clean[: max_length - 1].rstrip() + "…"
    return clean


def load_service_defs(path: Path) -> list[dict[str, Any]]:
    """Read service definitions from JSON and check the minimum fields."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ValueError(f"Missing services file: {path}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in {path}: {exc}") from exc

    if not isinstance(data, list) or not data:
        raise ValueError(f"{path} must contain a non-empty JSON list")

    for index, service in enumerate(data):
        if not isinstance(service, dict):
            raise ValueError(f"Service {index} must be an object")
        if not service.get("id") or not service.get("type"):
            raise ValueError(f"Service {index} needs id and type")
    return data


def resolve_services(service_defs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Turn service definitions into live display items."""
    resolved = []
    for service in service_defs:
        # Each service type knows how to resolve itself from the system
        service_type = str(service.get("type", "static"))
        if service_type == "clock":
            item = clock_service(service)
        elif service_type == "memory":
            item = memory_service(service)
        elif service_type == "battery":
            item = battery_service(service)
        elif service_type == "command":
            item = command_service(service)
        elif service_type == "clipboard":
            item = clipboard_service(service)
        elif service_type == "tailscale":
            item = tailscale_service(service)
        else:
            item = static_service(service)
        resolved.append(item)
    return resolved


def clipboard_service(service: dict[str, Any]) -> dict[str, Any]:
    """Show the most recent clipboard entry in the Waybar interface."""
    history_path = Path(service.get("history") or DEFAULT_CLIPBOARD_HISTORY)
    clipboard = load_clipboard_history(history_path)
    visible_item = next(
        (item for item in clipboard if is_clipboard_history_item(item)),
        None,
    )

    if visible_item:
        icon = clipboard_type_icon(visible_item)
        summary = summarize_clipboard_text(visible_item, max_length=50)
        text = f"{icon} {summary}".strip()
        tooltip = visible_item.replace("\n", " ")
    else:
        text = f" {service.get('label', 'Clipboard')}".strip()
        tooltip = "Clipboard history is empty"
    return with_visuals(service, {"text": text, "tooltip": tooltip})


def load_clipboard_history(path: Path) -> list[str]:
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []
    if isinstance(data, list):
        return [str(item) for item in data if isinstance(item, str)]
    return []


def static_service(service: dict[str, Any]) -> dict[str, Any]:
    """Render a service using only the values already present in services.json."""
    return with_visuals(
        service,
        {
            "text": str(service.get("text") or service.get("label") or service.get("id")),
            "tooltip": str(service.get("tooltip") or service.get("label") or service.get("id")),
        },
    )


def clock_service(service: dict[str, Any]) -> dict[str, Any]:
    """Show the current local time."""
    now = datetime.now()
    return with_visuals(
        service,
        {
            "text": f"{service.get('icon', '').strip()} {now:%H:%M}".strip(),
            "tooltip": now.strftime("%A, %d %B %Y\n%H:%M:%S"),
        },
    )


def memory_service(service: dict[str, Any]) -> dict[str, Any]:
    """Read /proc/meminfo and show used memory over total memory."""
    meminfo = {}
    for line in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
        key, value = line.split(":", 1)
        meminfo[key] = int(value.strip().split()[0])

    total_gib = meminfo["MemTotal"] / 1024 / 1024
    available_gib = meminfo.get("MemAvailable", 0) / 1024 / 1024
    used_gib = total_gib - available_gib
    icon = str(service.get("icon", "")).strip()
    return with_visuals(
        service,
        {
            "text": f"{icon} {used_gib:.1f}G/{total_gib:.1f}G".strip(),
            "tooltip": f"Memory used: {used_gib:.1f} GiB\nMemory total: {total_gib:.1f} GiB",
        },
    )


def battery_service(service: dict[str, Any]) -> dict[str, Any]:
    """Read the first battery from /sys and show capacity plus charging state."""
    batteries = sorted(Path("/sys/class/power_supply").glob("BAT*"))
    if not batteries:
        return with_visuals(service, {"text": " AC", "tooltip": "No battery found"})

    battery = batteries[0]
    capacity = (battery / "capacity").read_text(encoding="utf-8").strip()
    status = (battery / "status").read_text(encoding="utf-8").strip()
    icon = "" if status == "Charging" else str(service.get("icon", "")).strip()
    return with_visuals(
        service,
        {
            "text": f"{icon} {capacity}%",
            "tooltip": f"Battery: {capacity}%\nStatus: {status}",
        },
    )


def command_service(service: dict[str, Any]) -> dict[str, Any]:
    """Run a Waybar-style JSON script, such as the existing Wi-Fi/Bluetooth scripts."""
    command = str(service.get("exec", "")).strip()
    if not command:
        return static_service(service)

    try:
        result = subprocess.run(
            command,
            shell=True,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=10,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return static_service(service)

    try:
        payload = json.loads(result.stdout)
    except json.JSONDecodeError:
        payload = {"text": result.stdout.strip() or str(service.get("label", service["id"]))}

    text = str(payload.get("text") or service.get("label") or service["id"])
    tooltip = str(payload.get("tooltip") or service.get("label") or service["id"])
    return with_visuals(service, {"text": text, "tooltip": tooltip})


def tailscale_service(service: dict[str, Any]) -> dict[str, Any]:
    """Show Tailscale connection status and current exit node in Waybar."""
    try:
        result = subprocess.run(
            ["tailscale", "status", "--json"],
            capture_output=True, text=True, timeout=10, check=False,
        )
    except FileNotFoundError:
        return with_visuals(service, {
            "text": f"{service.get('icon', '')} ?",
            "tooltip": "tailscale not installed",
        })
    except subprocess.TimeoutExpired:
        return with_visuals(service, {
            "text": f"{service.get('icon', '')} ?",
            "tooltip": "tailscale status timed out",
        })

    if result.returncode != 0:
        return with_visuals(service, {
            "text": f"{service.get('icon', '')} Off",
            "tooltip": "Tailscale is not running",
        })

    try:
        data = json.loads(result.stdout)
    except json.JSONDecodeError:
        return with_visuals(service, {
            "text": f"{service.get('icon', '')} ?",
            "tooltip": "failed to parse tailscale status",
        })

    self_data = data.get("Self") or {}
    online = self_data.get("Online", False)
    hostname = self_data.get("DNSName", "").rstrip(".")

    # Find active exit node
    exit_node_name = ""
    exit_node_ip = ""
    for peer_id, peer in data.get("Peer", {}).items():
        if peer.get("ExitNode"):
            exit_node_name = peer.get("DNSName", "").rstrip(".")
            exit_node_ip = (peer.get("TailscaleIPs") or [""])[0]
            break

    icon = str(service.get("icon", "")).strip()

    if online:
        if exit_node_name:
            node_label = exit_node_name.split(".")[0] if "." in exit_node_name else exit_node_name
            text = f"{icon} {node_label}"
            tooltip = f"Tailscale: Connected via {exit_node_name}\nIP: {exit_node_ip}"
        else:
            host_label = hostname.split(".")[0] if "." in hostname else hostname
            text = f"{icon} {host_label}"
            tooltip = f"Tailscale: Connected as {hostname}"
        return with_visuals(service, {"text": text, "tooltip": tooltip})
    else:
        return with_visuals(service, {
            "text": f"{icon} Off",
            "tooltip": "Tailscale is not connected",
        })


def with_visuals(service: dict[str, Any], item: dict[str, Any]) -> dict[str, Any]:
    """Copy styling/action fields from services.json onto a live item."""
    merged = dict(item)
    for key in ("id", "type", "label", "class", "background", "foreground", "command"):
        if key in service:
            merged[key] = service[key]
    return merged
