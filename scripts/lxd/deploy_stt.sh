#!/usr/bin/env bash
set -euo pipefail

NAME=${NAME:-ai-stt}
IMAGE=${IMAGE:-images:ubuntu/22.04}
PROFILE=${PROFILE:-ai-cpu}
STT_MODEL=${STT_MODEL:-small.en}
STT_COMPUTE=${STT_COMPUTE:-auto}

if ! lxc profile show "$PROFILE" >/dev/null 2>&1; then
  echo "[!] Profile $PROFILE not found. Creating standard profiles..."
  bash scripts/lxd/create_profiles.sh
fi

echo "[+] Launching $NAME ($IMAGE) STT (faster-whisper)"
lxc launch "$IMAGE" "$NAME" --profile default --profile "$PROFILE" \
  --config=user.user-data="$(cat infra/lxd/cloud-init-stt.yaml)" \
  --config=environment.STT_MODEL="$STT_MODEL" \
  --config=environment.STT_COMPUTE="$STT_COMPUTE"

echo "[i] Expose STT port if needed: lxc config device add $NAME proxystt proxy listen=tcp:0.0.0.0:8081 connect=tcp:127.0.0.1:8081"
echo "[i] IP: $(lxc list "$NAME" -c 4 --format csv | cut -d ' ' -f1)"

