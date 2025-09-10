#!/usr/bin/env bash
set -euo pipefail

echo "==> Telcom AI Server: dev bootstrap"

# 1) Ensure data dir
mkdir -p data

# 2) Create .env if missing and set sane dev defaults
if [ ! -f .env ]; then
  echo "- Copying .env.example to .env"
  cp -n .env.example .env
  # Set SQLite, mock LLM, disable pollers by default
  sed -i 's|^#\?\s*DATABASE_URL=.*|DATABASE_URL=sqlite:///data/app.db|' .env || true
  sed -i 's|^#\?\s*LLM_PROVIDER=.*|LLM_PROVIDER=mock|' .env || true
  sed -i 's|^#\?\s*ENABLE_POLLERS=.*|ENABLE_POLLERS=0|' .env || true
  sed -i 's|^#\?\s*USE_TIMESCALE=.*|USE_TIMESCALE=0|' .env || true
  # Generate UI cookie secret
  secret=$(python3 - <<'PY'
import secrets
print(secrets.token_hex(32))
PY
)
  if ! grep -q '^UI_COOKIE_SECRET=' .env; then
    echo "UI_COOKIE_SECRET=$secret" >> .env
  else
    sed -i "s|^UI_COOKIE_SECRET=.*|UI_COOKIE_SECRET=$secret|" .env
  fi
fi

# 3) Create venv and install requirements
if [ ! -d .venv ]; then
  echo "- Creating virtualenv (.venv)"
  python3 -m venv .venv
fi
. .venv/bin/activate
python -m pip install --upgrade pip
pip install -r services/requirements.txt

# 4) Initialize database schema (imports app/db)
echo "- Initializing database"
python - <<'PY'
import os
os.environ.setdefault('PYTHONPATH','.')
from services.server.db import init_db
init_db()
print('DB initialized')
PY

echo "==> Bootstrap complete. Next: make dev-run (and optionally make dev-seed)"

