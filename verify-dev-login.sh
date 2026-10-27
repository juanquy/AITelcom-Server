#!/usr/bin/env bash
# Local smoke check for the login/session behaviour: starts the dev server, then
# proves a bad password gets no cookie, a good one reaches the console, and
# anonymous callers are refused. Reads the password from .env; keeps nothing.
# Requires the project venv to have services/requirements.txt installed.
set -u
cd "$(dirname "$0")"
PW=$(grep '^ADMIN_PASSWORD=' .env | head -1 | cut -d= -f2-)
echo "password read from .env: ${#PW} chars, starts '${PW:0:4}'"

PYTHONPATH="$(pwd)/services" .venv/bin/python -m uvicorn server.main:app \
  --host 127.0.0.1 --port 8099 >/tmp/dev-server.log 2>&1 &
SRV=$!
trap 'kill "$SRV" 2>/dev/null' EXIT

for _ in $(seq 1 30); do
  curl -s -o /dev/null http://127.0.0.1:8099/healthz && break
  sleep 1
done

B=http://127.0.0.1:8099
echo -n "wrong password      -> "; curl -s -c /tmp/jar-bad.txt -o /dev/null -w '%{http_code} %{redirect_url}\n' \
  -X POST "$B/login" -d "username=admin" -d "password=definitely-not-it"
echo "  cookie handed out on failure: $(grep -c session /tmp/jar-bad.txt) (want 0)"
echo -n "correct password    -> "; curl -s -c /tmp/jar.txt -o /dev/null -w '%{http_code} %{redirect_url}\n' \
  -X POST "$B/login" -d "username=admin" -d "password=$PW"
echo "authenticated pages (expect 200):"
for path in /overview /console /admin/users /me/preferences /debug/config; do
  printf "  %-18s %s\n" "$path" "$(curl -s -b /tmp/jar.txt -o /dev/null -w '%{http_code}' "$B$path")"
done
echo "anonymous, no cookie (expect 401):"
printf "  %-18s %s\n" "/debug/config" "$(curl -s -o /dev/null -w '%{http_code}' "$B/debug/config")"
