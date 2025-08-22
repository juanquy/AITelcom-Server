#!/usr/bin/env bash
set -euo pipefail

NAME=${NAME:-ai-vllm}
IMAGE=${IMAGE:-images:ubuntu/22.04}
PROFILE=${PROFILE:-ai-gpu-big}
MODELS_HOST_PATH=${MODELS_HOST_PATH:-}

if ! incus profile show "$PROFILE" >/dev/null 2>&1; then
  echo "[!] Profile $PROFILE not found. Creating standard profiles..."
  bash "$(dirname "$0")/create_profiles.sh"
fi

echo "[+] Launching $NAME with vLLM cloud-init"
incus launch "$IMAGE" "$NAME" --profile default --profile "$PROFILE" \
  --config=user.user-data="$(cat infra/incus/cloud-init-vllm.yaml)"

if [[ -n "$MODELS_HOST_PATH" ]]; then
  echo "[+] Attaching host models dir: $MODELS_HOST_PATH -> /models (ro)"
  bash "$(dirname "$0")/attach_models.sh" "$NAME" "$MODELS_HOST_PATH" /models models ro
fi

echo "[i] Expose port 8000 if needed (OpenAI-compatible):"
echo "    incus config device add $NAME proxy8000 proxy listen=tcp:0.0.0.0:8000 connect=tcp:127.0.0.1:8000"
echo "[i] Then set LLM_PROVIDER=vllm and LLM_BASE_URL=http://<vllm_ip>:8000"

