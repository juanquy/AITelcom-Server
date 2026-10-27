#!/bin/bash
set -e

# Telcom AI Server - Bare Metal / LXC Installer for Ubuntu
# Run as root (sudo)

if [ "$EUID" -ne 0 ]; then
  echo "Please run as root"
  exit 1
fi

APP_DIR="/opt/telcom-ai"
USER="telcom"
DB_NAME="telcomai"
DB_USER="telcom"
DB_PASS="change_me"  # Change this in production!

echo ">>> Updating system packages..."
apt-get update
apt-get install -y python3 python3-venv python3-dev libpq-dev gcc postgresql postgresql-contrib nginx git

echo ">>> Setting up PostgreSQL..."
service postgresql start
# Create DB user and DB if not exists
sudo -u postgres psql -tc "SELECT 1 FROM pg_user WHERE usename = '$DB_USER'" | grep -q 1 || sudo -u postgres psql -c "CREATE USER $DB_USER WITH PASSWORD '$DB_PASS';"
sudo -u postgres psql -tc "SELECT 1 FROM pg_database WHERE datname = '$DB_NAME'" | grep -q 1 || sudo -u postgres psql -c "CREATE DATABASE $DB_NAME OWNER $DB_USER;"

echo ">>> Creating application user and directory..."
id -u $USER &>/dev/null || useradd -r -s /bin/bash $USER
mkdir -p $APP_DIR
chown $USER:$USER $APP_DIR

echo ">>> Copying application files..."
# Assuming script is run from the repo root or we clone it
# For this script, we assume we are inside the repo
cp -r services $APP_DIR/
cp -r infra $APP_DIR/
if [ -f .env ]; then
    cp .env $APP_DIR/
else
    cp .env.example $APP_DIR/.env
fi
chown -R $USER:$USER $APP_DIR

# The app refuses to boot without a session signing key rather than falling back
# to a published default, so make sure the deployed .env carries a real one
# instead of the blank template value.
if ! grep -qE '^UI_COOKIE_SECRET=[A-Za-z0-9_-]{32,}' $APP_DIR/.env; then
    secret=$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')
    if grep -q '^UI_COOKIE_SECRET=' $APP_DIR/.env; then
        sed -i "s|^UI_COOKIE_SECRET=.*|UI_COOKIE_SECRET=$secret|" $APP_DIR/.env
    else
        echo "UI_COOKIE_SECRET=$secret" >> $APP_DIR/.env
    fi
    echo ">>> Generated UI_COOKIE_SECRET in $APP_DIR/.env"
fi
# .env now holds the session signing key: keep it owner-only.
chmod 600 $APP_DIR/.env

echo ">>> Setting up Python environment..."
su - $USER -c "cd $APP_DIR && python3 -m venv .venv"
su - $USER -c "cd $APP_DIR && .venv/bin/pip install --upgrade pip"
su - $USER -c "cd $APP_DIR && .venv/bin/pip install -r services/requirements.txt"

echo ">>> Installing Systemd Service..."
cp deploy/telcom-server.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable telcom-server
systemctl restart telcom-server

echo ">>> Installation Complete!"
echo "Check status with: systemctl status telcom-server"
echo "Logs: journalctl -u telcom-server -f"
