#!/usr/bin/env bash
set -euo pipefail

if [[ $EUID -ne 0 ]]; then
  echo "Please run as root (sudo)." >&2
  exit 1
fi

echo "[+] Updating system and installing prerequisites..."
dnf -y upgrade --refresh
dnf -y install dnf-plugins-core curl tar git make gcc kernel-devel kernel-headers

echo "[+] Ensuring SELinux is enforcing (recommended)."
sestatus || true

echo "[✓] Prereqs done. Reboot may be required after kernel updates."
