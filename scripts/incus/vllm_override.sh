#!/usr/bin/env bash
set -euo pipefail

# Update vLLM systemd service ExecStart inside an Incus instance via drop-in
# Usage: vllm_override.sh <instance_name> [vLLM args...]
# Example:
#   scripts/incus/vllm_override.sh ai-vllm --model /models/model --dtype auto --tensor-parallel-size 2

NAME=${1:-}
shift || true
ARGS="$*"

if [[ -z "$NAME" ]]; then
  echo "Usage: $0 <instance_name> [vLLM args...]" >&2
  exit 1
fi

if ! incus info "$NAME" >/dev/null 2>&1; then
  echo "[!] Instance '$NAME' not found" >&2
  exit 1
fi

# Ensure sensible defaults for host/port if not provided
CMD_ARGS="$ARGS"
if [[ "$CMD_ARGS" != *"--host"* ]]; then
  CMD_ARGS+=" --host 0.0.0.0"
fi
if [[ "$CMD_ARGS" != *"--port "* && "$CMD_ARGS" != *"--port="* ]]; then
  CMD_ARGS+=" --port 8000"
fi

UNIT_DIR="/etc/systemd/system/vllm.service.d"
OVERRIDE="$UNIT_DIR/override.conf"
EXEC="/opt/vllm/venv/bin/python -m vllm.entrypoints.openai.api_server $CMD_ARGS"

echo "[+] Writing systemd drop-in to $NAME:$OVERRIDE"
incus exec "$NAME" -- bash -lc "mkdir -p '$UNIT_DIR' && cat > '$OVERRIDE' <<'EOF'
[Service]
ExecStart=
ExecStart=/opt/vllm/venv/bin/python -m vllm.entrypoints.openai.api_server $CMD_ARGS
EOF
systemctl daemon-reload && systemctl restart vllm && systemctl is-active vllm"

echo "[✓] vLLM service updated. Current ExecStart:"
incus exec "$NAME" -- bash -lc "systemctl cat vllm | sed -n '1,200p' | sed -n '/\[Service\]/,
$p' | sed -n '/ExecStart/p'"

