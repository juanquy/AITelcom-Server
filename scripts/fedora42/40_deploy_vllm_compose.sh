#!/usr/bin/env bash
set -euo pipefail

MODEL_NAME=${MODEL_NAME:-"llama-3-8b-instruct"}
MODEL_PATH=${MODEL_PATH:-"/models/model"}

echo "[+] Preparing docker compose with vLLM..."
echo "[i] Ensure your model exists at $MODEL_PATH"

cat <<EOF
Next steps:
1) Edit infra/compose/docker-compose.yml and uncomment the vllm service.
2) Mount your model directory in the vllm service (e.g., - /models:/models:ro).
3) Set .env with:
   LLM_PROVIDER=vllm
   LLM_BASE_URL=http://vllm:8000
   LLM_MODEL=$MODEL_NAME
4) Start: docker compose -f infra/compose/docker-compose.yml up --build
EOF

exit 0
