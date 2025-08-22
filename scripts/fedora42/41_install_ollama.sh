#!/usr/bin/env bash
set -euo pipefail

if [[ $EUID -ne 0 ]]; then
  echo "Please run as root (sudo)." >&2
  exit 1
fi

echo "[+] Installing Ollama (online method)..."
curl -fsSL https://ollama.com/install.sh | sh
systemctl enable --now ollama || true

echo "[i] To run with Docker instead, enable the 'ollama' service in infra/compose/docker-compose.yml."
echo "[i] To add models: 'ollama pull llama3:8b' or 'ollama pull mistral'"
echo "[✓] Ollama installed. API at http://localhost:11434"
