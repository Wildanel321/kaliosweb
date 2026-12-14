#!/usr/bin/env bash
set -euo pipefail

SWAP_PATH="${1:-/swapfile}"
SWAP_SIZE="${2:-1G}"

if [[ $EUID -ne 0 ]]; then
	echo "Run setup_swap.sh as root." >&2
	exit 1
fi

if swapon --show | grep -q "$SWAP_PATH"; then
	echo "Swap already active at $SWAP_PATH."
	exit 0
fi

if [[ -f "$SWAP_PATH" ]]; then
	echo "File $SWAP_PATH already exists. Skipping creation."
	exit 0
fi

echo "Creating $SWAP_SIZE swapfile at $SWAP_PATH..."
fallocate -l "$SWAP_SIZE" "$SWAP_PATH" || dd if=/dev/zero of="$SWAP_PATH" bs=1M count=1024 status=progress
chmod 600 "$SWAP_PATH"
mkswap "$SWAP_PATH"
swapon "$SWAP_PATH"

if ! grep -q "^${SWAP_PATH} " /etc/fstab; then
	echo "${SWAP_PATH} none swap sw 0 0" >> /etc/fstab
fi

sysctl -w vm.swappiness=20 >/dev/null
echo "vm.swappiness=20" > /etc/sysctl.d/99-kaliwebos-swap.conf
echo "Swap configured and enabled ($SWAP_SIZE)."
