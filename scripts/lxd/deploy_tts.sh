#!/usr/bin/env bash
set -euo pipefail

NAME=${NAME:-ai-tts}
IMAGE=${IMAGE:-images:ubuntu/22.04}
PROFILE=${PROFILE:-ai-cpu}
PIPER_VOICE=${PIPER_VOICE:-/opt/piper/en_US-amy-medium.onnx}
PIPER_VOICE_CFG=${PIPER_VOICE_CFG:-/opt/piper/en_US-amy-medium.onnx.json}

if ! lxc profile show "$PROFILE" >/dev/null 2>&1; then
  echo "[!] Profile $PROFILE not found. Creating standard profiles..."
  bash scripts/lxd/create_profiles.sh
fi

echo "[+] Launching $NAME ($IMAGE) TTS (Piper)"
lxc launch "$IMAGE" "$NAME" --profile default --profile "$PROFILE" \
  --config=user.user-data="$(cat infra/lxd/cloud-init-tts.yaml)" \
  --config=environment.PIPER_VOICE="$PIPER_VOICE" \
  --config=environment.PIPER_VOICE_CFG="$PIPER_VOICE_CFG"

echo "[i] Expose TTS port if needed: lxc config device add $NAME proxytts proxy listen=tcp:0.0.0.0:8082 connect=tcp:127.0.0.1:8082"
echo "[i] IP: $(lxc list "$NAME" -c 4 --format csv | cut -d ' ' -f1)"

