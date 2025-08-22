#!/usr/bin/env bash
set -euo pipefail

set +u
if [[ -f .env ]]; then
  echo "[i] .env exists, backing up to .env.bak"
  cp .env .env.bak
fi
set -u

cat > .env <<'ENV'
LLM_PROVIDER=ollama
LLM_BASE_URL=http://ollama:11434
LLM_MODEL=llama3:8b
LLM_MAX_TOKENS=512
LLM_TEMPERATURE=0.2
ENV

echo "[i] Ensure the 'ollama' service is enabled in infra/compose/docker-compose.yml or Ollama is running on the host."
echo "[✓] Server configured for Ollama provider."
