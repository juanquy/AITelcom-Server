#!/usr/bin/env bash
set -euo pipefail

KUBECONFIG=${KUBECONFIG:-/etc/rancher/k3s/k3s.yaml}
export KUBECONFIG

echo "[+] Deploying vLLM StatefulSet in Kubernetes..."
echo "[i] Edit infra/k8s/vllm-statefulset.yaml to point to your model volume."

kubectl apply -f infra/k8s/vllm-statefulset.yaml
kubectl -n telcom-ai rollout status statefulset/vllm --timeout=5m || true

echo "[i] Set the server env to use vLLM and redeploy if needed."
echo "[✓] vLLM deployment applied."
