#!/usr/bin/env bash
set -euo pipefail

NAME=${NAME:-ai-server}
IMAGE=${IMAGE:-images:fedora/42}
PROFILE=${PROFILE:-ai-cpu}
REPO_PATH=${REPO_PATH:-$(pwd)}

echo "[+] Ensuring Incus is initialized (run 'incus admin init' if not)."

if ! incus profile show "$PROFILE" >/dev/null 2>&1; then
  echo "[!] Profile $PROFILE not found. Creating standard profiles..."
  bash scripts/incus/create_profiles.sh
fi

echo "[+] Launching $NAME from $IMAGE with cloud-init"
incus launch "$IMAGE" "$NAME" --profile default --profile "$PROFILE" \
  --config=user.user-data="$(cat infra/incus/cloud-init-server.yaml)"

echo "[+] Attaching host repo and data to /opt/telcom-ai"
incus config device add "$NAME" repo disk source="$REPO_PATH" path=/opt/telcom-ai
incus config device add "$NAME" data disk source="$REPO_PATH/data" path=/opt/telcom-ai/data || true

echo "[i] Wait a few seconds, then check service: incus exec $NAME -- systemctl status telcom-ai --no-pager"
echo "[i] Access UI at: http://$(incus list "$NAME" -c 4 --format csv | cut -d ' ' -f1):8080/ui"
