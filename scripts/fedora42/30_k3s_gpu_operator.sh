#!/usr/bin/env bash
set -euo pipefail

if [[ $EUID -ne 0 ]]; then
  echo "Please run as root (sudo)." >&2
  exit 1
fi

echo "[+] Installing k3s (single-node Kubernetes)..."
curl -sfL https://get.k3s.io | INSTALL_K3S_EXEC="server --write-kubeconfig-mode 644" sh -
systemctl enable --now k3s

export KUBECONFIG=/etc/rancher/k3s/k3s.yaml
echo "KUBECONFIG is $KUBECONFIG"

echo "[+] Installing Helm..."
curl -fsSL https://raw.githubusercontent.com/helm/helm/main/scripts/get-helm-3 | bash

echo "[+] Installing NVIDIA GPU Operator via Helm..."
helm repo add nvidia https://nvidia.github.io/gpu-operator
helm repo update
helm upgrade --install gpu-operator nvidia/gpu-operator -n gpu-operator --create-namespace \
  --set toolkit.enabled=true

echo "[i] Wait for all gpu-operator pods to be Ready: kubectl -n gpu-operator get pods"
echo "[✓] k3s + GPU Operator installed."
