#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
INSTALL_DIR="/opt/kaliwebos"
DATA_DIR="/var/lib/kaliwebos"
SERVICE_USER="kaliwebos"

if [[ $EUID -ne 0 ]]; then
	echo "Error: update.sh must be run as root." >&2
	exit 1
fi

echo "Updating KaliWebOS code (preserving database and user configuration)..."
rm -rf "$INSTALL_DIR/backend" "$INSTALL_DIR/helper"
cp -r "$REPO_ROOT/backend" "$INSTALL_DIR/backend"
cp -r "$REPO_ROOT/helper" "$INSTALL_DIR/helper"

"$INSTALL_DIR/venv/bin/pip" install --upgrade "$INSTALL_DIR/backend" "$INSTALL_DIR/helper"

if [[ -d "$REPO_ROOT/frontend/build" ]]; then
	rm -rf "$DATA_DIR/www"/*
	cp -r "$REPO_ROOT/frontend/build"/* "$DATA_DIR/www/"
	chown -R "$SERVICE_USER:$SERVICE_USER" "$DATA_DIR/www"
elif command -v npm >/dev/null 2>&1; then
	(cd "$REPO_ROOT/frontend" && npm ci && npm run build)
	rm -rf "$DATA_DIR/www"/*
	cp -r "$REPO_ROOT/frontend/build"/* "$DATA_DIR/www/"
	chown -R "$SERVICE_USER:$SERVICE_USER" "$DATA_DIR/www"
fi

cp "$SCRIPT_DIR/systemd/kaliwebos-helper.service" /etc/systemd/system/kaliwebos-helper.service
cp "$SCRIPT_DIR/systemd/kaliwebos-backend.service" /etc/systemd/system/kaliwebos-backend.service
systemctl daemon-reload
systemctl restart kaliwebos-helper.service
systemctl restart kaliwebos-backend.service
systemctl reload caddy.service || true

sleep 2
curl -fsS http://127.0.0.1:8000/api/v1/health
echo ""
echo "KaliWebOS updated safely. Existing database at $DATA_DIR/kaliwebos.db was preserved."
