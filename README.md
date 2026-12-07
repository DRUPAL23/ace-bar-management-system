# ACE Bar Management System (ABMS)

LAN-first point-of-sale and stock-control system for a single bar in Kenya, with a tenant-aware backend foundation.

## Sprint 0–1 implementation
- React + TypeScript + Vite mobile-responsive web frontend
- Supabase Auth sign-in using project URL and anon key
- FastAPI backend with JWT verification and organization membership / role checks
- PostgreSQL schema, Alembic migration and Supabase RLS read policies
- Product register and bottle/serving pricing
- Inventory receiving with append-only movement ledger
- POS for bottle and measured serving sales
- Cash, card, bank transfer and M-Pesa payment records
- Database-backed dashboard summary
- Docker Compose and GitHub Actions CI workflow

## Architecture
The intended deployment is a local bar server on the LAN. Phones/tablets use the frontend over Wi-Fi. Core POS and stock workflows run against the local API/database. Daraja callbacks and offsite backups require internet connectivity.

## Quick start
1. Copy .env.example to .env and set a strong database password and JWT verification configuration.
2. Run docker compose up --build -d.
3. Run docker compose exec api alembic upgrade head.
4. API docs: http://SERVER_LAN_IP:8000/docs.
5. Frontend: cd frontend && cp .env.example .env.local && npm install && npm run dev -- --host 0.0.0.0.
6. Configure VITE_SUPABASE_URL, VITE_SUPABASE_ANON_KEY and VITE_API_URL in frontend/.env.local.

Create users in Supabase Auth and add corresponding rows in organization_members, with a valid branch_id and supported role. The first organization and branch must be provisioned by an administrator.

## Security caveats
- Never put a Supabase service-role key in the browser.
- Current API JWT verifier supports HS256 secret verification. Supabase projects using asymmetric JWT signing need JWKS-based verification before production.
- Use a least-privilege PostgreSQL role for the API. Database owner/service-role connections bypass RLS.
- Enable TLS/reverse proxy, firewall restrictions, encrypted backups and secret rotation before public exposure.

## Known gaps / next sprints
Shift opening/closing, staff administration, approval workflows, stock counts/adjustments, supplier purchasing, M-Pesa Daraja STK Push and callback verification, payment reconciliation, PDF/XLSX reports, audit logs, subscription billing and monitoring are not complete. M-Pesa payments remain pending verification and must not be treated as settled until a verified callback flow is delivered.

## Validation status
Source has been committed, but tests and builds must run in CI or on the deployment host. A successful GitHub write is not evidence of a passing test or production readiness.
