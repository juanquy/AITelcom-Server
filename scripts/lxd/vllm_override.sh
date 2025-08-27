#!/usr/bin/env bash
set -euo pipefail

# Write a systemd override for vLLM inside an LXD instance and restart it.

INSTANCE=${1:?instance}
shift

ARGS="$*"

if [[ -z "$ARGS" ]]; then
  echo "Usage: $0 <instance> [vLLM args, e.g. --model /models/model --dtype auto]"
  exit 1
fi

TMP=$(mktemp)
cat > "$TMP" <<EOF
[Service]
ExecStart=
ExecStart=/opt/vllm/venv/bin/python -m vllm.entrypoints.openai.api_server $ARGS --host 0.0.0.0 --port 8000
EOF

echo "[+] Writing override to $INSTANCE:/etc/systemd/system/vllm.service.d/override.conf"
lxc exec "$INSTANCE" -- mkdir -p /etc/systemd/system/vllm.service.d
lxc file push "$TMP" "$INSTANCE"/etc/systemd/system/vllm.service.d/override.conf
lxc exec "$INSTANCE" -- systemctl daemon-reload
lxc exec "$INSTANCE" -- systemctl restart vllm
rm -f "$TMP"

echo "[✓] vLLM override applied and service restarted"

