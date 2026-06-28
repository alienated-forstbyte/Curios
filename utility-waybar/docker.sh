#!/usr/bin/env bash
# CLI helper for managing the utility-waybar container lifecycle and debugging.
set -euo pipefail

cd "$(dirname "$0")"
CMD="${RWR_DOCKER:-docker}"

case "${1:-help}" in
  build)
    # Build the container image from the Dockerfile
    $CMD build -t utility-waybar .
    ;;
  up|start)
    # Start the container in detached mode via docker compose
    $CMD compose up -d
    ;;
  down|stop)
    $CMD compose down
    ;;
  restart)
    $CMD compose restart
    ;;
  logs)
    # Tail container logs (useful for debugging service resolution)
    $CMD compose logs "${2:--f}" utility-waybar
    ;;
  exec)
    # Run an arbitrary command inside the running container
    shift
    $CMD exec -it utility-waybar "$@"
    ;;
  show)
    # Print the Waybar JSON the module would output for the current service
    $CMD exec utility-waybar python3 /app/scripts/rotating_waybar.py show --window-size 1
    ;;
  next|prev)
    # Rotate to the next/previous service and signal Waybar to redraw
    $CMD exec utility-waybar python3 /app/scripts/rotating_waybar.py "$1" --refresh-signal 8
    ;;
  config)
    # Print the Waybar module snippet for copy-paste into config
    echo "Add this to your Waybar config:"
    echo ""
    cat waybar-module.jsonc
    ;;
  status)
    # Quick check if the container is currently running
    if $CMD ps --format '{{.Names}}' 2>/dev/null | grep -qx 'utility-waybar'; then
      echo "utility-waybar container is RUNNING"
    else
      echo "utility-waybar container is STOPPED"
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
