# Local deployment and operations

1. Use an always-on Linux mini-PC, desktop, or Raspberry Pi-class server on the bar router. Android devices are clients, not the recommended 24/7 database host.
2. Copy `.env.example` to `.env`; set unique random values for both secrets.
3. Run `docker compose up --build -d`.
4. Bootstrap the first owner once:
   `curl -X POST "http://SERVER_LAN_IP:8000/api/auth/bootstrap-owner?username=owner&full_name=Bar%20Owner&password=USE_A_LONG_PASSWORD"`
5. API docs: `http://SERVER_LAN_IP:8000/docs`.

Back up with `docker compose exec -T db pg_dump -U abms abms > abms-backup.sql` and test restores. Restrict port 8000 to the private LAN. Do not expose it publicly without TLS, firewalling and production hardening.

M-Pesa entries are deliberately **pending**. Production Daraja integration must verify signed/trusted server callbacks, transaction reference, amount, account and idempotency before confirmation. The frontend must never confirm payments.

Stock is stored in millilitres. A 750ml bottle sale deducts 750ml; a 30ml serving sale deducts 30ml. Stock receipt, adjustment and sale operations write inventory movement records. Sale posting and stock deduction share one DB transaction.
