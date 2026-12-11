# High-Concurrency Financial Transaction Processing System

A readable educational backend project built with FastAPI and PostgreSQL. It demonstrates payment creation, idempotency, signed gateway callbacks, wallet ledger entries, refunds, settlements, reconciliation and the transactional-outbox pattern.

## Technology

- Python 3.11+
- FastAPI
- PostgreSQL
- SQLAlchemy 2
- Redis service included in Docker Compose for future distributed-lock/rate-limit extensions
- Pytest

## 1. Start PostgreSQL and Redis

Install Docker Desktop, then run:

```bash
docker compose up -d
```

## 2. Create a virtual environment

Windows PowerShell:

```powershell
python -m venv venv
venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env` if you use a different database password. The Compose defaults are user `postgres`, password `postgres`, database `payment_db`.

## 3. Run the API

```powershell
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/docs.

All business endpoints except the public health endpoint require `X-API-Key`, using the value configured in `.env`.

## 4. Create a payment

`POST /api/payments`

Header:
`X-API-Key: replace-with-a-long-random-api-key`
`Idempotency-Key: order-1001`

Body:

```json
{
  "customer_id": "customer-001",
  "amount_paise": 5000000,
  "currency": "INR"
}
```

Money is stored as integer paise. `5000000` paise equals ₹50,000.

## 5. Send a signed gateway callback

The callback signature is HMAC-SHA256 of the exact raw JSON request body, using `GATEWAY_WEBHOOK_SECRET`. Header name: `X-Gateway-Signature`.

Example body:

```json
{
  "gateway_event_id": "evt-1001",
  "payment_id": 1,
  "status": "success",
  "gateway_reference": "gw-abc-123"
}
```

Generate a signature locally for testing:

```python
import hashlib, hmac, json
secret = b"replace-with-a-long-random-webhook-secret"
body = json.dumps({
    "gateway_event_id": "evt-1001",
    "payment_id": 1,
    "status": "success",
    "gateway_reference": "gw-abc-123"
}, separators=(",", ":")).encode()
print(hmac.new(secret, body, hashlib.sha256).hexdigest())
```

Send that exact compact JSON body and printed signature in Swagger or curl. The signature will not match if the request body bytes change.

## 6. Test duplicate callback protection

Send the same signed callback five times with the same `gateway_event_id`. The callback event has a unique database constraint, the payment row is locked during processing, and the ledger has a uniqueness rule. The wallet should receive one credit only.

For a concurrency test, send the same event concurrently from several clients and confirm the wallet and ledger still show one credit.

## 7. Refund a payment

`POST /api/refunds`

Headers: `X-API-Key` and `Idempotency-Key: refund-1001`

Body:

```json
{
  "payment_id": 1,
  "amount_paise": 100000
}
```

This example refunds ₹1,000. The API checks that the payment succeeded, the refund total does not exceed the payment amount, and the wallet has sufficient balance.

## Other endpoints

- `GET /api/wallets/{customer_id}` — wallet balance
- `POST /api/settlements/daily` — creates a basic daily aggregate
- `POST /api/reconciliation/compare` — compares supplied gateway records with internal payment records
- `GET /docs` — interactive API documentation

## Transactional outbox and failed messages

Every important business change writes an outbox row in the same database transaction. Run `python worker.py` to process pending outbox rows. The example worker logs events; after five failures it writes a dead-letter record. Replace `deliver_event()` with a real RabbitMQ/Kafka publisher for a deployed system.

## Tests

```bash
pytest
```

## Important engineering notes and limitations

This is an assignment/reference implementation, not a production payment platform.

- PostgreSQL row locks and unique constraints provide the core concurrency protection. Redis is included in the local stack but a distributed lock implementation is not wired into the payment path; database transactions remain the source of truth.
- The worker demonstrates outbox delivery and a dead-letter table, but does not connect to RabbitMQ/Kafka.
- The settlement endpoint is a simplified aggregate. A real settlement system needs settlement windows, fee/tax calculations, payout status, and a link table marking which payments were included, to avoid including the same payments in later settlements.
- Reconciliation compares a supplied gateway report; production requires secure report ingestion, pagination, audit logs and exception workflows.
- API key authentication is a simple assignment-level guard. Production needs per-user identity, role-based access, secret rotation and secure storage.
- Add Alembic migrations, structured logs, metrics, tracing, load tests and gateway-specific signature verification before production use.
- Do not commit `.env` or real credentials to Git. Commit `.env.example` only.

## Concepts covered

ACID transactions, idempotency keys, database uniqueness constraints, row-level locking, ledger entries, webhook HMAC verification, transactional outbox, retry/DLQ demonstration, reconciliation, settlement aggregation and rate limiting.
