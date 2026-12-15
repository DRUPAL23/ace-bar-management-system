# ACE Quick Stockbook — Sprint 0–1

## Scope
Integrated Android-friendly PWA module for owner, manager, bartender and cashier workflows. The local-first client supports stock receipts, issues, wastage, adjustments and opening balances while offline.

## Quantity model
The existing ABMS inventory balance is stored as fractional bottle equivalents (Numeric(14,3)). The Stockbook accepts full bottles and loose millilitres, then converts both to bottle equivalents:

`bottle_equivalents = full_bottles + loose_ml / product.bottle_size_ml`

A movement's `quantity_delta` is positive for receipts/opening balances and negative for issues/wastage. The stock balance remains non-negative. Loose millilitres are displayed as an equivalent volume derived from bottle size.

## Local storage
IndexedDB database `ace-abms-stockbook` contains:
- `products`: cached product metadata required to work offline.
- `movements`: append-only movement events with UUID event IDs, actor, device timestamp, note and sync status.

The service worker caches the PWA shell and same-origin static assets. API requests and authenticated responses are never cached by the service worker.

## Synchronization contract
`POST /api/v1/inventory/offline-sync` accepts a batch of events. Each event has a UUID `event_id`; the server persists it as `inventory_movements.client_event_id` under a unique index. Replayed IDs are acknowledged as duplicates, not posted twice. The server validates organization, branch, role, product, event type and non-negative resulting balance inside a database transaction.

## Important operating rules
- Offline data is device-local until synchronized; browser storage must not be cleared.
- Staff must authenticate again before sync if their session expires.
- Local optimistic balances are advisory until the server accepts the batch.
- Multi-device concurrent stock changes can produce conflicts; the server rejects an event that would create negative stock. Staff must reconcile the count.
- Do not treat offline M-Pesa entries as verified payments.
- Production use requires HTTPS, tested backups and restore, device access controls, and tested migrations.

## Sprint 0–1 acceptance checks
- PWA shell can load from service worker cache after first successful online visit.
- Product metadata is cached in IndexedDB.
- Stock movements can be recorded without a network connection.
- Bottle and loose ml values convert using product bottle size.
- Movement ledger survives page reloads.
- Pending events retain stable UUIDs for retry-safe synchronization.
- Server sync rejects unauthorized, unknown-product, malformed and negative-stock events.
- Unique event IDs prevent duplicate posting.
