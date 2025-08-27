#!/usr/bin/env bash
set -euo pipefail

# Usage: attach_models.sh <instance> <host_path> [container_path=/models] [device_name=models] [mode=ro|rw]

INSTANCE=${1:?instance name}
HOST_PATH=${2:?host models path}
CONTAINER_PATH=${3:-/models}
DEVICE_NAME=${4:-models}
MODE=${5:-ro}

echo "[+] Attaching $HOST_PATH to $INSTANCE:$CONTAINER_PATH ($MODE)"
lxc config device add "$INSTANCE" "$DEVICE_NAME" disk source="$HOST_PATH" path="$CONTAINER_PATH" readonly=$([[ "$MODE" == "ro" ]] && echo true || echo false)

