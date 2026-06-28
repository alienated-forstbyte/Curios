#!/usr/bin/env bash
# CLI helper for managing the network-waybar container lifecycle and debugging.
set -euo pipefail

cd "$(dirname "$0")"
CMD="${RWR_DOCKER:-docker}"

case "${1:-help}" in
  build)
    # Build the container image from the Dockerfile
    $CMD build -t rotating-waybar .
    ;;
  up|start)
    # Start the container with host networking and necessary volume mounts
    # for D-Bus (NetworkManager), Tailscale socket, and state persistence
    $CMD run -d --name rotating-waybar --network host \
      --security-opt label=disable \
      --label waybar.module=network \
      -v /run/dbus/system_bus_socket:/run/dbus/system_bus_socket \
      -v /var/run/tailscale/tailscaled.sock:/var/run/tailscale/tailscaled.sock \
      -v "$HOME/.local/state/rotating-waybar:$HOME/.local/state/rotating-waybar:Z" \
      -v "$HOME/.config/waybar/scripts:$HOME/.config/waybar/scripts:Z" \
      -v /etc/localtime:/etc/localtime:ro \
      -e HOME="$HOME" \
      -e TZ=Asia/Kolkata \
      rotating-waybar
    ;;
  down|stop)
    $CMD rm -f rotating-waybar 2>/dev/null || true
    ;;
  restart)
    $CMD rm -f rotating-waybar 2>/dev/null || true
    sleep 1
    "$0" up
    ;;
  logs)
    # Tail container logs for debugging service queries
    $CMD logs "${2:--f}" rotating-waybar
    ;;
  exec)
    # Run an arbitrary command inside the running container
    shift
    $CMD exec -it rotating-waybar "$@"
    ;;
  show)
    # Print the Waybar JSON the module would output for the current service
    $CMD exec rotating-waybar python3 /app/scripts/rotating_waybar.py show --window-size 1
    ;;
  next|prev)
    # Rotate to the next/previous service and signal Waybar to redraw
    $CMD exec rotating-waybar python3 /app/scripts/rotating_waybar.py "$1" --refresh-signal 8
    ;;
  config)
    # Print the Waybar module snippet for copy-paste into config
    echo "Add this to your Waybar config:"
    echo ""
    cat waybar-module.jsonc
    ;;
  status)
    # Quick check if the container is currently running
    if $CMD ps --format '{{.Names}}' 2>/dev/null | grep -qx 'rotating-waybar'; then
      echo "rotating-waybar container is RUNNING"
    else
      echo "rotating-waybar container is STOPPED"
    fi
    ;;
  *)
    echo "Usage: $0 <command>"
    echo ""
    echo "Commands:"
    echo "  build          Build the Docker image"
    echo "  up | start     Start the container (detached)"
    echo "  down | stop    Stop the container"
    echo "  restart        Restart the container"
    echo "  logs [opts]    Follow container logs"
    echo "  exec <cmd>     Run arbitrary command in container"
    echo "  show           Show current Waybar output"
    echo "  next           Rotate to next service"
    echo "  prev           Rotate to previous service"
    echo "  config         Print the Waybar module config snippet"
    echo "  status         Check if container is running"
    echo ""
    echo "Set RWR_DOCKER=podman to use podman instead of docker."
    ;;
esac
