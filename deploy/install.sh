#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
INSTALL_DIR="/opt/kaliwebos"
DATA_DIR="/var/lib/kaliwebos"
ETC_DIR="/etc/kaliwebos"
RUN_DIR="/run/kaliwebos"
SERVICE_USER="kaliwebos"

if [[ $EUID -ne 0 ]]; then
	echo "Error: install.sh must be run as root (sudo bash deploy/install.sh)." >&2
	exit 1
fi

if [[ ! -f /etc/os-release ]] || ! grep -qi '^ID=kali' /etc/os-release; then
	echo "Error: KaliWebOS installer requires Kali Linux (/etc/os-release ID=kali)." >&2
	exit 1
fi

echo "[1/8] Checking and installing system dependencies..."
apt-get update -y
apt-get install -y --no-install-recommends python3 python3-venv python3-pip caddy curl iproute2

if [[ ! -d "$REPO_ROOT/frontend/build" ]]; then
	if ! command -v npm >/dev/null 2>&1; then
		echo "Installing nodejs and npm to build frontend static bundle..."
		apt-get install -y --no-install-recommends nodejs npm
	fi
fi

echo "[2/8] Creating dedicated service user '$SERVICE_USER'..."
if ! getent group "$SERVICE_USER" >/dev/null 2>&1; then
	groupadd --system "$SERVICE_USER"
fi
if ! id -u "$SERVICE_USER" >/dev/null 2>&1; then
	useradd --system --gid "$SERVICE_USER" --home-dir "$DATA_DIR" --shell /usr/sbin/nologin "$SERVICE_USER"
fi

echo "[3/8] Preparing directories..."
mkdir -p "$INSTALL_DIR" "$DATA_DIR/www" "$ETC_DIR" "$RUN_DIR"
chown -R "$SERVICE_USER:$SERVICE_USER" "$DATA_DIR"
chown root:"$SERVICE_USER" "$RUN_DIR"
chmod 0750 "$RUN_DIR"

echo "[4/8] Installing backend, helper, and Python virtual environment..."
rm -rf "$INSTALL_DIR/backend" "$INSTALL_DIR/helper"
cp -r "$REPO_ROOT/backend" "$INSTALL_DIR/backend"
cp -r "$REPO_ROOT/helper" "$INSTALL_DIR/helper"

if [[ ! -d "$INSTALL_DIR/venv" ]]; then
	python3 -m venv "$INSTALL_DIR/venv"
fi
"$INSTALL_DIR/venv/bin/pip" install --upgrade pip
"$INSTALL_DIR/venv/bin/pip" install "$INSTALL_DIR/backend" "$INSTALL_DIR/helper"

if [[ ! -f "$ETC_DIR/kaliwebos.env" ]]; then
	cp "$SCRIPT_DIR/env.example" "$ETC_DIR/kaliwebos.env"
	chown root:"$SERVICE_USER" "$ETC_DIR/kaliwebos.env"
	chmod 0640 "$ETC_DIR/kaliwebos.env"
fi

echo "[5/8] Installing static frontend..."
if [[ ! -d "$REPO_ROOT/frontend/build" ]]; then
	(cd "$REPO_ROOT/frontend" && npm ci && npm run build)
fi
rm -rf "$DATA_DIR/www"/*
cp -r "$REPO_ROOT/frontend/build"/* "$DATA_DIR/www/"
chown -R "$SERVICE_USER:$SERVICE_USER" "$DATA_DIR/www"

echo "[6/8] Optional swap check for 2 GB RAM optimization..."
TOTAL_MEM_MB=$(awk '/MemTotal/ {print int($2/1024)}' /proc/meminfo)
ACTIVE_SWAP_MB=$(awk '/SwapTotal/ {print int($2/1024)}' /proc/meminfo)
if [[ "$TOTAL_MEM_MB" -le 2500 && "$ACTIVE_SWAP_MB" -eq 0 ]]; then
	if [[ "${KALIWEBOS_ENABLE_SWAP:-}" == "1" ]]; then
		bash "$SCRIPT_DIR/setup_swap.sh" /swapfile 1G
	elif [[ -t 0 ]]; then
		read -r -p "Detected ${TOTAL_MEM_MB} MB RAM with no swap. Create 1G swapfile? [y/N]: " ans
		if [[ "$ans" =~ ^[Yy]$ ]]; then
			bash "$SCRIPT_DIR/setup_swap.sh" /swapfile 1G
		fi
	fi
fi

echo "[7/8] Configuring systemd services and Caddy HTTPS..."
cp "$SCRIPT_DIR/systemd/kaliwebos-helper.service" /etc/systemd/system/kaliwebos-helper.service
cp "$SCRIPT_DIR/systemd/kaliwebos-backend.service" /etc/systemd/system/kaliwebos-backend.service

SITE_ADDR="${KALIWEBOS_DOMAIN:-:443}"
if [[ "$SITE_ADDR" == ":443" || "$SITE_ADDR" =~ ^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
	TLS_LINE="tls internal"
else
	TLS_LINE=""
fi

if [[ -f /etc/caddy/Caddyfile && ! -f /etc/caddy/Caddyfile.pre-kaliwebos ]]; then
	cp /etc/caddy/Caddyfile /etc/caddy/Caddyfile.pre-kaliwebos
fi
sed -e "s|__SITE_ADDRESS__|${SITE_ADDR}|g" -e "s|__TLS_DIRECTIVE__|${TLS_LINE}|g" \
	"$SCRIPT_DIR/caddy/Caddyfile.template" > /etc/caddy/Caddyfile

echo "[8/8] Initializing administrator account and starting services..."
if [[ -n "${KALIWEBOS_ADMIN_USER:-}" && -n "${KALIWEBOS_ADMIN_PASS:-}" ]]; then
	PYTHONPATH="$INSTALL_DIR/backend" KALIWEBOS_DATA_DIR="$DATA_DIR" \
		"$INSTALL_DIR/venv/bin/python" -m app.cli_init_admin \
		--username "$KALIWEBOS_ADMIN_USER" --password "$KALIWEBOS_ADMIN_PASS"
else
	PYTHONPATH="$INSTALL_DIR/backend" KALIWEBOS_DATA_DIR="$DATA_DIR" \
		"$INSTALL_DIR/venv/bin/python" -m app.cli_init_admin
fi
chown -R "$SERVICE_USER:$SERVICE_USER" "$DATA_DIR"

systemctl daemon-reload
systemctl enable --now kaliwebos-helper.service
systemctl enable --now kaliwebos-backend.service
systemctl enable --now caddy.service
systemctl reload caddy.service || systemctl restart caddy.service

echo "Running health verification..."
sleep 2
curl -fsS http://127.0.0.1:8000/api/v1/health
echo ""
echo "KaliWebOS installation complete. Access via HTTPS on ${SITE_ADDR} (restrict remote access via VPN/tunnel)."
