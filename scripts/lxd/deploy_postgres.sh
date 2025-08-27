#!/usr/bin/env bash
set -euo pipefail

NAME=${NAME:-ai-postgres}
IMAGE=${IMAGE:-images:ubuntu/22.04}
PROFILE=${PROFILE:-ai-cpu}

if ! lxc profile show "$PROFILE" >/dev/null 2>&1; then
  echo "[!] Profile $PROFILE not found. Creating standard profiles..."
  bash scripts/lxd/create_profiles.sh
fi

echo "[+] Launching $NAME ($IMAGE) with Postgres cloud-init"
lxc launch "$IMAGE" "$NAME" --profile default --profile "$PROFILE" \
  --config=user.user-data="$(cat infra/lxd/cloud-init-postgres.yaml)"

echo "[i] Wait ~20-40s, then check: lxc exec $NAME -- systemctl status postgresql --no-pager"
echo "[i] Default DB: postgresql://telcom:telcom123@<ip>:5432/telcom_ai"
echo "[i] IP: $(lxc list "$NAME" -c 4 --format csv | cut -d ' ' -f1)"

