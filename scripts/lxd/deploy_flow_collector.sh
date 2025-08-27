#!/usr/bin/env bash
set -euo pipefail

NAME=${NAME:-ai-flow}
IMAGE=${IMAGE:-images:ubuntu/22.04}
PROFILE=${PROFILE:-ai-cpu}
SITE_ID=${SITE_ID:-site-unknown}
POST_URL=${POST_URL:-http://127.0.0.1:8080/ingest/flow}
POST_TOKEN=${POST_TOKEN:-}

if ! lxc profile show "$PROFILE" >/dev/null 2>&1; then
  echo "[!] Profile $PROFILE not found. Creating standard profiles..."
  bash scripts/lxd/create_profiles.sh
fi

echo "[+] Launching $NAME ($IMAGE) flow collector"
lxc launch "$IMAGE" "$NAME" --profile default --profile "$PROFILE" \
  --config=user.user-data="$(cat infra/lxd/cloud-init-flow.yaml)" \
  --config=environment.SITE_ID="$SITE_ID" \
  --config=environment.POST_URL="$POST_URL" \
  --config=environment.POST_TOKEN="$POST_TOKEN"

echo "[i] Expose sFlow (6343) and NetFlow (2055) and IPFIX (4739) if needed:"
echo "    lxc config device add $NAME proxy6343 proxy listen=tcp:0.0.0.0:6343 connect=tcp:127.0.0.1:6343"
echo "    lxc config device add $NAME proxy2055 proxy listen=udp:0.0.0.0:2055 connect=udp:127.0.0.1:2055"
echo "    lxc config device add $NAME proxy4739 proxy listen=udp:0.0.0.0:4739 connect=udp:127.0.0.1:4739"
echo "[i] IP: $(lxc list "$NAME" -c 4 --format csv | cut -d ' ' -f1)"

