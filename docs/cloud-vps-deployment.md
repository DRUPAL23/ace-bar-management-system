# ABMS cloud VPS deployment (IP-first)

This runbook deploys the current Sprint 0–1 application on a new Ubuntu VPS. It is a controlled pilot deployment, not a declaration of production readiness. Use a domain and HTTPS before processing real staff credentials, customer data or payment operations.

## Target topology

- Public: TCP 22 (SSH, preferably restricted to your administration IP) and TCP 80 (temporary IP-first HTTP).
- Public later: TCP 443 after TLS is configured.
- Private Docker network: FastAPI and PostgreSQL.
- Only the Nginx web container publishes a host port.
- PostgreSQL has no published host port. FastAPI has no published host port.
- Do not create provider firewall rules for TCP 5432 or 8000.

## Recommended initial VPS

Ubuntu 24.04 LTS, 2 vCPU, 4 GB RAM, 80 GB SSD/NVMe, static public IPv4. Confirm the provider's supported image and network/firewall controls before provisioning. Allocate more disk if retaining many backups or receipts.

## 1. Provider console

1. Create a new Ubuntu 24.04 LTS VPS and assign a static public IPv4 address.
2. Add your SSH public key during creation. Do not enable password SSH login if the provider supports key-only setup.
3. In the provider firewall/security group, allow TCP 22 only from your administration IP where possible, and TCP 80 from the internet for the initial web test.
4. Do not allow TCP 5432, 8000, or other database/application ports from the internet.
5. Keep the provider console/recovery access available until SSH and firewall verification are complete.

## 2. First SSH connection and host provisioning

From Termux or a computer, connect using your private key locally (never upload or paste the private key into chat):

    ssh -i ~/.ssh/YOUR_KEY ubuntu@YOUR_VPS_IP

The default account may differ by image/provider. Confirm it in the provider console.

Upload or clone the repository after SSH access is verified. Then run:

    sudo bash deploy/provision-ubuntu.sh

If your SSH daemon uses a non-standard port, verify the script's UFW rule before enabling the firewall. Keep the current SSH session open and test a second SSH connection before closing it. Restrict the provider firewall SSH source to your own IP.

## 3. Configure application secrets

From the repository root:

    cp .env.example .env
    chmod 600 .env
    openssl rand -hex 32
    openssl rand -hex 32

Use the first random value for POSTGRES_PASSWORD and the second for JWT_SECRET. Hex output avoids URL-reserved characters in the current database URL. Set CORS_ORIGINS=http://YOUR_VPS_IP for the temporary IP-first deployment. Never commit .env or paste secrets into chat.

Example .env shape (replace both placeholders with independently generated values):

    POSTGRES_PASSWORD=REPLACE_WITH_FIRST_64_HEX_CHAR_VALUE
    JWT_SECRET=REPLACE_WITH_SECOND_64_HEX_CHAR_VALUE
    CORS_ORIGINS=http://YOUR_VPS_IP

## 4. Build and start

    docker compose --env-file .env -f deploy/docker-compose.vps.yml config
    docker compose --env-file .env -f deploy/docker-compose.vps.yml up -d --build
    docker compose --env-file .env -f deploy/docker-compose.vps.yml ps
    curl -fsS http://127.0.0.1/health

Open http://YOUR_VPS_IP in a phone browser. HTTP is only for a controlled initial smoke test. Do not sign in with a reused or important password over public HTTP. Do not enter real operational data until HTTPS is active.

## 5. Create the first owner safely

Do not use the public HTTP bootstrap endpoint: its password is passed in the URL. Run the interactive prompt inside the API container instead:

    docker compose --env-file .env -f deploy/docker-compose.vps.yml exec api python -m app.bootstrap

Use a unique password of at least 14 characters. Store it in your password manager. The bootstrap command refuses to run if any user already exists.

## 6. Backups

Create and verify a manual backup:

    bash deploy/backup-db.sh

Schedule it daily with root's crontab (adjust the repository path):

    15 2 * * * cd /opt/ace-bar-management-system && /bin/bash deploy/backup-db.sh >> /var/log/abms-backup.log 2>&1

The local backup directory is not an off-site backup. Configure a separate encrypted off-site destination with credentials stored outside the repository, and perform a restore drill before live use. Protect backups as sensitive financial/operational data.

## 7. Domain and HTTPS cutover

When a domain is available:
1. Create an A record to the VPS static IP and wait for DNS propagation.
2. Configure a TLS reverse proxy (for example, Caddy or Nginx with ACME certificates) on TCP 80/443.
3. Redirect HTTP to HTTPS; enable HSTS only after HTTPS is confirmed.
4. Update CORS_ORIGINS to the exact HTTPS origin, rebuild/restart the stack, and verify login/API requests.
5. Restrict provider and host firewalls to SSH administration plus 80/443.
6. Do not expose FastAPI or PostgreSQL directly.

The current IP-first Nginx config is HTTP-only. Do not treat it as secure transport.

## 8. Operational verification

    docker compose --env-file .env -f deploy/docker-compose.vps.yml ps
    docker compose --env-file .env -f deploy/docker-compose.vps.yml logs --tail=100
    curl -fsS http://127.0.0.1/health
    curl -sSI http://127.0.0.1/

Check that:
- only TCP 80 is published by the application stack;
- PostgreSQL and API ports are not public;
- /docs, /redoc, and /openapi.json return 404 through the public proxy;
- /health returns healthy;
- the owner can sign in after TLS is enabled;
- backup creation and restore have been tested.

## Known release blockers

This repository currently uses SQLAlchemy create_all, not versioned Alembic migrations; automated tests and production monitoring are not yet complete; M-Pesa payments remain pending until a verified Daraja callback integration exists; the UI is a limited inventory overview rather than a complete POS. Before live operation, add migrations, automated tests, payment callback verification/idempotency, audit/shift controls, alerting, TLS, off-site backups and a tested restore procedure.
