#!/usr/bin/env bash
set -euo pipefail

if [[ $EUID -ne 0 ]]; then
  echo "Please run as root (sudo)." >&2
  exit 1
fi

echo "[+] Setting sysctl and disabling swap for Kubernetes..."
swapoff -a || true
sed -ri '/\sswap\s/s/^#?/#/' /etc/fstab || true
cat <<EOF >/etc/sysctl.d/99-kubernetes-cri.conf
net.bridge.bridge-nf-call-iptables  = 1
net.ipv4.ip_forward                 = 1
net.bridge.bridge-nf-call-ip6tables = 1
EOF
modprobe br_netfilter
sysctl --system

echo "[+] Installing kubeadm, kubelet, kubectl..."
cat <<'REPO' > /etc/yum.repos.d/kubernetes.repo
[kubernetes]
name=Kubernetes
baseurl=https://pkgs.k8s.io/core:/stable:/v1.30/rpm/
enabled=1
gpgcheck=1
gpgkey=https://pkgs.k8s.io/core:/stable:/v1.30/rpm/repodata/repomd.xml.key
REPO

dnf -y install kubelet kubeadm kubectl
systemctl enable --now kubelet

echo "[+] Using containerd as CRI"
dnf -y install containerd.io || true
mkdir -p /etc/containerd
containerd config default > /etc/containerd/config.toml
systemctl enable --now containerd

echo "[i] Initialize control plane (single-node demo): kubeadm init --pod-network-cidr=10.244.0.0/16"
echo "[i] After init, install CNI (e.g., Calico) and GPU Operator via Helm."
echo "[✓] kubeadm prerequisites installed."
