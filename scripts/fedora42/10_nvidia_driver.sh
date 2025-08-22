#!/usr/bin/env bash
set -euo pipefail

if [[ $EUID -ne 0 ]]; then
  echo "Please run as root (sudo)." >&2
  exit 1
fi

echo "[+] Enabling RPM Fusion for NVIDIA drivers..."
FEDORA_VER=$(rpm -E %fedora)
dnf -y install https://download1.rpmfusion.org/free/fedora/rpmfusion-free-release-${FEDORA_VER}.noarch.rpm \
                https://download1.rpmfusion.org/nonfree/fedora/rpmfusion-nonfree-release-${FEDORA_VER}.noarch.rpm

echo "[+] Installing NVIDIA akmod driver and CUDA userspace..."
dnf -y install akmod-nvidia xorg-x11-drv-nvidia-cuda

echo "[i] Building akmod may take time and requires a reboot."
echo "[✓] NVIDIA driver install initiated. Reboot recommended."
