#!/usr/bin/env bash
set -euo pipefail

HERE=$(cd "$(dirname "$0")/.." && pwd)
cd "$HERE"

if [ ! -d .venv ]; then
  python3 -m venv .venv
fi
. .venv/bin/activate

python -m pip install --upgrade pip
pip install -r services/requirements.txt

export UVICORN_RELOAD=${UVICORN_RELOAD:-1}
if [ -f "certs/key.pem" ] && [ -f "certs/cert.pem" ]; then
  echo "Starting with HTTPS..."
  exec uvicorn services.server.main:create_app \
    --factory --host 0.0.0.0 --port 8080 \
    --ssl-keyfile certs/key.pem \
    --ssl-certfile certs/cert.pem
else
  echo "Starting with HTTP (no certs found)..."
  exec uvicorn services.server.main:create_app \
    --factory --host 0.0.0.0 --port 8080
fi

