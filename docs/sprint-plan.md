# Sprint plan

## Sprint 0 — foundation
- [x] Repository skeleton, architecture and LAN deployment definition
- [x] FastAPI + PostgreSQL + Docker Compose
- [x] JWT login and role guards
- [x] Core relational schema and API docs
- [ ] Alembic migration history and CI pipeline

## Sprint 1 — core POS and stock
- [x] Product register API
- [x] Stock receiving and adjustment ledger
- [x] Bottle/serving conversion in ml
- [x] Atomic POS sale and stock deduction
- [x] Cash confirmed; M-Pesa pending
- [x] Android-friendly PWA sign-in and stock overview
- [ ] Receipt printing, shift close, wastage, complimentary/staff consumption
- [ ] PostgreSQL integration and end-to-end tests

Acceptance: 750ml bottle deducts 750ml; 30ml serving deducts 30ml; no negative stock; every stock movement writes a ledger entry; M-Pesa is not confirmed until trusted callback validation.
