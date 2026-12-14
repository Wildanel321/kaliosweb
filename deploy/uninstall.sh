#!/usr/bin/env bash
set -euo pipefail

INSTALL_DIR="/opt/kaliwebos"
DATA_DIR="/var/lib/kaliwebos"
ETC_DIR="/etc/kaliwebos"
RUN_DIR="/run/kaliwebos"
SERVICE_USER="kaliwebos"

if [[ $EUID -ne 0 ]]; then
	echo "Error: uninstall.sh must be run as root." >&2
	exit 1
fi

echo "Stopping KaliWebOS services..."
systemctl disable --now kaliwebos-backend.service 2>/dev/null || true
systemctl disable --now kaliwebos-helper.service 2>/dev/null || true
rm -f /etc/systemd/system/kaliwebos-backend.service /etc/systemd/system/kaliwebos-helper.service
systemctl daemon-reload

echo "Removing application files under $INSTALL_DIR..."
rm -rf "$INSTALL_DIR" "$RUN_DIR"

if [[ -f /etc/caddy/Caddyfile.pre-kaliwebos ]]; then
	mv /etc/caddy/Caddyfile.pre-kaliwebos /etc/caddy/Caddyfile
	systemctl reload caddy.service 2>/dev/null || true
fi

PURGE_DATA="n"
if [[ "${1:-}" == "--purge-data" ]]; then
	PURGE_DATA="y"
elif [[ -t 0 ]]; then
	read -r -p "Delete KaliWebOS database and user data in $DATA_DIR and $ETC_DIR? [y/N]: " PURGE_DATA
fi

if [[ "$PURGE_DATA" =~ ^[Yy]$ ]]; then
	rm -rf "$DATA_DIR" "$ETC_DIR"
	if id -u "$SERVICE_USER" >/dev/null 2>&1; then
		userdel "$SERVICE_USER" || true
	fi
	echo "All KaliWebOS data and service user removed."
else
	echo "Preserved $DATA_DIR and $ETC_DIR."
fi

echo "KaliWebOS uninstall complete."
