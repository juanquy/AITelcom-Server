#!/usr/bin/env bash
set -euo pipefail

ARCHIVE=${1:-"./telcom-images.tar"}

if [[ ! -f "$ARCHIVE" ]]; then
  echo "Usage: $0 /path/to/images.tar" >&2
  exit 1
fi

echo "[+] Loading images from $ARCHIVE"
docker load -i "$ARCHIVE"
echo "[✓] Images loaded. You can now run docker compose up."
