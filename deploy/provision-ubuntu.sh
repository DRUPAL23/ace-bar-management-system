#!/usr/bin/env bash
set -Eeuo pipefail

if [[ "$(id -u)" -ne 0 ]]; then
  echo "Run as root: sudo bash deploy/provision-ubuntu.sh" >&2
  exit 1
fi
if ! grep -qi 'ubuntu' /etc/os-release; then
  echo "This script supports Ubuntu only." >&2
  exit 1
fi

export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get upgrade -y
apt-get install -y docker.io docker-compose-v2 ufw fail2ban unattended-upgrades ca-certificates curl
systemctl enable --now docker
systemctl enable --now fail2ban
systemctl enable --now unattended-upgrades

# Permit the active SSH port before enabling UFW; detect it from SSH_CONNECTION
# when invoked from an SSH session, otherwise retain the standard port 22 rule.
SSH_PORT=22
if [[ -n "${SSH_CONNECTION:-}" ]]; then
  read -r _ _ _ SSH_PORT <<< "$SSH_CONNECTION"
fi
ufw allow "${SSH_PORT}/tcp"
ufw allow 80/tcp
# Add 443/tcp only after a domain and TLS listener are configured.
ufw --force default deny incoming
ufw --force default allow outgoing
ufw --force enable

echo "Provisioning complete. Verify SSH access in a second terminal before closing this session."
docker --version
docker compose version
ufw status verbose
