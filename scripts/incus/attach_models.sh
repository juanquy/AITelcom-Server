#!/usr/bin/env bash
set -euo pipefail

# Attach a host models directory into an Incus instance
# Usage: attach_models.sh <instance_name> <host_source_path> [container_target_path=/models] [device_name=models] [mode=ro|rw]

NAME=${1:-}
SOURCE=${2:-}
TARGET=${3:-/models}
DEVICE=${4:-models}
MODE=${5:-ro}

if [[ -z "$NAME" || -z "$SOURCE" ]]; then
  echo "Usage: $0 <instance_name> <host_source_path> [container_target_path=/models] [device_name=models] [mode=ro|rw]" >&2
  exit 1
fi

if [[ ! -d "$SOURCE" ]]; then
  echo "[!] Host path '$SOURCE' does not exist or is not a directory" >&2
  exit 1
fi

if ! incus info "$NAME" >/dev/null 2>&1; then
  echo "[!] Instance '$NAME' not found" >&2
  exit 1
fi

echo "[+] Attaching '$SOURCE' to '$NAME' at '$TARGET' as device '$DEVICE' ($MODE)"

# Remove existing device with the same name if present (idempotent)
if incus config device show "$NAME" "$DEVICE" >/dev/null 2>&1; then
  incus config device remove "$NAME" "$DEVICE" || true
fi

if [[ "$MODE" == "ro" ]]; then
  incus config device add "$NAME" "$DEVICE" disk source="$SOURCE" path="$TARGET" readonly=true
else
  incus config device add "$NAME" "$DEVICE" disk source="$SOURCE" path="$TARGET"
fi

echo "[✓] Attached. Inside container, models are at $TARGET"

