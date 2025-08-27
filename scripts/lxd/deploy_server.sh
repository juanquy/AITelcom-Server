#!/usr/bin/env bash
set -euo pipefail

NAME=${NAME:-ai-server}
IMAGE=${IMAGE:-images:fedora/42}
PROFILE=${PROFILE:-ai-cpu}
REPO_PATH=${REPO_PATH:-$(pwd)}

# Auto-select cloud-init by distro based on IMAGE string.
cloud_init=""
if echo "$IMAGE" | grep -qi "ubuntu"; then
  cloud_init="infra/lxd/cloud-init-server-ubuntu.yaml"
elif echo "$IMAGE" | grep -qi "fedora"; then
  cloud_init="infra/lxd/cloud-init-server-fedora.yaml"
else
  echo "[!] Unsupported IMAGE for auto-detect: $IMAGE"
  echo "    Use an Ubuntu or Fedora image (e.g., images:ubuntu/22.04 or images:fedora/42)"
  exit 1
fi

echo "[+] Ensuring LXD is initialized (run 'lxd init' if not)."

if ! lxc profile show "$PROFILE" >/dev/null 2>&1; then
  echo "[!] Profile $PROFILE not found. Creating standard profiles..."
  bash scripts/lxd/create_profiles.sh
fi

echo "[+] Launching $NAME from $IMAGE with cloud-init ($cloud_init)"
lxc launch "$IMAGE" "$NAME" --profile default --profile "$PROFILE" \
  --config=user.user-data="$(cat "$cloud_init")"

echo "[+] Attaching host repo and data to /opt/telcom-ai"
lxc config device add "$NAME" repo disk source="$REPO_PATH" path=/opt/telcom-ai
lxc config device add "$NAME" data disk source="$REPO_PATH/data" path=/opt/telcom-ai/data || true

echo "[i] Wait a few seconds, then check service: lxc exec $NAME -- systemctl status telcom-ai --no-pager"
echo "[i] Access UI at: http://$(lxc list "$NAME" -c 4 --format csv | cut -d ' ' -f1):8080/ui"
