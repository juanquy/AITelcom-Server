#!/usr/bin/env bash
set -euo pipefail

NAME=${NAME:-ai-ollama}
IMAGE=${IMAGE:-images:ubuntu/22.04}
PROFILE=${PROFILE:-ai-gpu}
MODELS_HOST_PATH=${MODELS_HOST_PATH:-}

if ! lxc profile show "$PROFILE" >/dev/null 2>&1; then
  echo "[+] Creating profile $PROFILE"
  lxc profile create "$PROFILE"
  lxc profile set "$PROFILE" limits.cpu=8 limits.memory=16GiB
  lxc profile device add "$PROFILE" gpu gpu || true
fi

echo "[+] Launching $NAME with Ollama cloud-init"
lxc launch "$IMAGE" "$NAME" --profile default --profile "$PROFILE" \
  --config=user.user-data="$(cat infra/lxd/cloud-init-ollama.yaml)"

if [[ -n "$MODELS_HOST_PATH" ]]; then
  echo "[+] Attaching host models dir: $MODELS_HOST_PATH -> /models (ro)"
  bash "$(dirname "$0")/attach_models.sh" "$NAME" "$MODELS_HOST_PATH" /models models ro
fi

echo "[i] Expose port 11434 if needed (host bridge must allow):"
echo "    lxc config device add $NAME proxy11434 proxy listen=tcp:0.0.0.0:11434 connect=tcp:127.0.0.1:11434"
echo "[i] Then set LLM_PROVIDER=ollama and LLM_BASE_URL=http://<ollama_ip>:11434"

