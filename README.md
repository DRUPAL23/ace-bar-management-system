# ACE Bar Management System (ABMS)

LAN-first point-of-sale and stock-control system for a single bar in Kenya.

## Sprint 0–1 scope
- React + TypeScript PWA starter (Android-friendly)
- FastAPI backend with JWT authentication and role-aware endpoints
- PostgreSQL schema and Docker Compose deployment
- Product register with bottle size and serving size in millilitres
- Immutable inventory movement ledger
- POS sales for bottles and measured servings
- Cash and M-Pesa payment recording; M-Pesa starts as **pending** until server-side Daraja verification is added
- Basic sales and stock endpoints, OpenAPI documentation, and automated backend tests

## Architecture
The local server runs the API and PostgreSQL on the bar's LAN. Phones/tablets open the PWA over Wi-Fi. The core POS and stock workflows do not require internet access. Internet is required for external M-Pesa Daraja callbacks and optional remote backups.

## Quick start
1. Copy `.env.example` to `.env` and set a strong `JWT_SECRET` and database password.
2. Run `docker compose up --build -d`.
3. Open `http://SERVER_LAN_IP:8000/docs` for the API.
4. Frontend development: `cd frontend && npm install && npm run dev -- --host 0.0.0.0`.

The frontend is a PWA starter; API endpoints are the source of truth for sales and inventory. Do not expose the API directly to the public internet without TLS, firewalling, backups, and production hardening.

## Default roles
owner, manager, bartender, cashier, stock_controller. Create the first owner using the bootstrap command documented in `docs/operations.md`.

## Important controls
- Quantities are stored in millilitres to handle partial bottles accurately.
- Sale posting and stock deduction occur in one database transaction.
- Inventory movements are append-only; corrections use compensating movements.
- Negative stock is rejected by default.
- M-Pesa requests are never marked paid from a client-side claim.

## Project status
Sprint 0–1 foundation. Production readiness still requires deployment-specific secrets, TLS/reverse proxy, backups, Daraja credentials and callback validation, device testing, and operational acceptance tests.
