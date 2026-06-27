# Rotating Waybar

A small Waybar custom module that shows a sliding row of personal labels, status lines, shortcuts, and little actions.

It is built as a drop-in folder rather than a system package: keep it anywhere, point Waybar at `scripts/rotating_waybar.py`, and edit `items.json` when you want to change what appears.

## What It Does

- Shows several items at a time in Waybar.
- Slides the row left or right when you click/scroll.
- Supports click actions:
  - Left click: next item
  - Right click: previous item
  - Middle click: run the current item's command
  - Scroll up/down: next/previous item
- Opens a popup launcher with all items using `rofi`, `wofi`, or `fuzzel` if installed.
- Outputs Waybar JSON with `text`, `tooltip`, `class`, and `alt`.
- Can refresh immediately on click using Waybar's realtime signal support.

## Files

- `items.json`: your personal rotating list.
- `scripts/rotating_waybar.py`: the module Waybar calls.
- `scripts/rotating-waybar-popup`: popup picker helper.
- `waybar-module.jsonc`: example Waybar module config.
- `style.css`: optional Waybar CSS.

## Quick Setup

From this folder:

```sh
cd "/home/atk_hypothermya/Herta/curio/Rotating Waybar"
```

Make the scripts executable:

```sh
chmod +x "scripts/rotating_waybar.py" "scripts/rotating-waybar-popup"
```

Test it in the terminal:

```sh
./scripts/rotating_waybar.py show
./scripts/rotating_waybar.py next
./scripts/rotating_waybar.py show
./scripts/rotating-waybar-popup
```

To use it in Waybar, copy the module from `waybar-module.jsonc` into your Waybar config. Replace `PROJECT_DIR` with this full path:

```text
/home/atk_hypothermya/Herta/curio/rotating-waybar
```

Then add this module name wherever you want it:

```jsonc
"modules-center": ["custom/rotating"]
```

Reload Waybar:

```sh
pkill -SIGUSR2 waybar
```

If your Waybar does not reload with `SIGUSR2`, restart it normally.

For instant click updates, keep the `signal` and `--refresh-signal` numbers matched in the config snippet.

## Direct Commands

Use these when testing or binding actions manually:

```sh
./scripts/rotating_waybar.py show
./scripts/rotating_waybar.py next --refresh-signal 8
./scripts/rotating_waybar.py prev --refresh-signal 8
./scripts/rotating_waybar.py run
./scripts/rotating_waybar.py popup
./scripts/rotating_waybar.py set --index 0 --refresh-signal 8
```

`show` prints the current visible row for Waybar. `next`, `prev`, and `set` only change the saved starting index.

The default row size is 5 items. To show a different number:

```sh
./scripts/rotating_waybar.py show --window-size 6
```

## Editing Items

Each item in `items.json` can have:

```json
{
  "text": "Focus",
  "icon": "󰌵",
  "tooltip": "Open focus tools",
  "class": "focus",
  "command": "kitty --title Focus"
}
```

`command` is optional. If it exists, middle-clicking the item runs it.

## Popup Picker

The popup helper tries these launchers in order:

1. `rofi`
2. `wofi`
3. `fuzzel`

The selected item's command runs after selection. If no launcher is installed, the helper prints the items in the terminal.
