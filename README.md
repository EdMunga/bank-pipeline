# Bank Pipeline

An event-driven banking system built with Node.js, Python, Kafka, Redis, and PostgreSQL. Deposits and transfers are processed asynchronously via Kafka topics with real-time fraud detection and dashboard analytics.

## Architecture

```
                            ┌──▶ Deposit Consumer ──┐
                            │                       │
Client ──HTTP──▶ API Gateway ──▶ Transfer Consumer ──┼──▶ PostgreSQL ◀──┐
                            │                       │                  │
                            └──▶ Fraud Detection ───┘                  │
                                                      │                │
                                                      └──▶ Redis ──────┘

                              Analytics Service ◀──────────────────────────┘
```

- **API Gateway** — Express server that validates requests and publishes events to Kafka
- **Deposit Consumer** — Listens to `bank.deposits`, updates balance in Redis + PostgreSQL
- **Transfer Consumer** — Listens to `bank.transfers`, performs atomic debit/credit with idempotency checks
- **Fraud Detection Service** — Consumes all events, applies 5 fraud rules, publishes alerts to `bank.alerts`
- **Analytics Service** — FastAPI dashboard with account/transaction/volume/fraud endpoints
- **PostgreSQL** — Source of truth for accounts, transactions, and fraud alerts
- **Redis** — Fast balance cache and fraud detection counters with TTL expiry
- **Kafka** — Durable event broker ensuring at-least-once delivery

## Quick Start

```bash
docker compose up --build
```

This starts all services: Zookeeper, Kafka, Redis, PostgreSQL, API Gateway, both consumers, Fraud Detection Service, and Analytics Service.

Seed data (3 accounts) is loaded automatically on first database startup.

## API Endpoints

### API Gateway (port 3001)

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/health` | Health check |
| `GET` | `/balance/:account_no` | Live balance from Redis |
| `POST` | `/deposit` | Queue a deposit |
| `POST` | `/transfer` | Queue a transfer |

### Analytics Service (port 8000)

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/health` | Health check |
| `GET` | `/dashboard/accounts` | Account summary (count, total, avg balance) |
| `GET` | `/dashboard/transactions` | Transaction breakdown by type/status |
| `GET` | `/dashboard/volume` | Daily transaction volume |
| `GET` | `/dashboard/top-accounts` | Top 10 accounts by balance |
| `GET` | `/dashboard/alerts` | Latest 100 fraud alerts |

### Fraud Detection Service (port 8001)

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/health` | Health check |

### Examples

```bash
# Deposit
curl -X POST http://localhost:3001/deposit \
  -H "Content-Type: application/json" \
  -d '{"account_no": "ACC-001", "amount": 500}'

# Transfer
curl -X POST http://localhost:3001/transfer \
  -H "Content-Type: application/json" \
  -d '{"from_account": "ACC-001", "to_account": "ACC-002", "amount": 200}'

# Check balance
curl http://localhost:3001/balance/ACC-001

# Analytics: account summary
curl http://localhost:8000/dashboard/accounts

# Analytics: daily volume
curl http://localhost:8000/dashboard/volume

# Analytics: fraud alerts
curl http://localhost:8000/dashboard/alerts
```

## Project Structure

```
bank-pipeline/
├── api-gateway/                     # Express REST API (port 3000)
│   ├── src/index.js
│   ├── Dockerfile
│   └── package.json
├── consumers/
│   ├── deposit-consumer/            # Processes bank.deposits
│   │   ├── src/index.js
│   │   ├── Dockerfile
│   │   └── package.json
│   └── transfer-consumer/           # Processes bank.transfers
│       ├── src/index.js
│       ├── Dockerfile
│       └── package.json
├── analytics-service/               # FastAPI dashboard (port 8000)
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py
│   │   ├── db.py
│   │   ├── schemas.py
│   │   └── routes/
│   │       ├── __init__.py
│   │       └── dashboard.py
│   ├── Dockerfile
│   └── requirements.txt
├── fraud-service/                   # Fraud detection engine
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py
│   │   ├── consumer.py
│   │   ├── db.py
│   │   └── schemas.py
│   ├── Dockerfile
│   └── requirements.txt
├── db/
│   └── init.sql                     # Schema + fraud_alerts + seed data
├── docker-compose.yml               # All services orchestration
└── README.md
```

## Fraud Detection Rules

| Rule | Trigger | Risk Level |
|------|---------|------------|
| **Large Transfer** | Transfer amount > $100,000 | HIGH |
| **Rapid Transfers** | > 5 transfers from same account in 60s | HIGH |
| **Balance Drain** | Transfer exceeds 90% of account balance | MEDIUM |
| **Self Transfer** | Sender account == receiver account | LOW |
| **Dormant Account** | No activity for 90 days, then large deposit | HIGH |

Alerts are published to the `bank.alerts` Kafka topic and persisted to the `fraud_alerts` PostgreSQL table.

## Kafka Topics

| Topic | Producer | Consumers |
|-------|----------|-----------|
| `bank.deposits` | API Gateway | Deposit Consumer, Fraud Detection |
| `bank.transfers` | API Gateway | Transfer Consumer, Fraud Detection |
| `bank.alerts` | Fraud Detection | (consumed by Analytics or external systems) |

## Key Design Decisions

- **Idempotency**: Every transaction has a UUID; duplicate Kafka messages are detected and skipped
- **Atomic transfers**: PostgreSQL transactions (BEGIN/COMMIT/ROLLBACK) ensure money is never lost or created
- **Cache-aside**: Redis is checked first for balances; on miss, PostgreSQL is queried and the cache is populated
- **Audit trail**: All operations — including failed transfers — are recorded in the `transactions` table
- **Fraud detection via Redis counters**: Rapid transfer detection uses Redis sorted sets with TTL expiry
- **Configurable thresholds**: All fraud rule parameters are set via environment variables
- **Microservice isolation**: Each service has its own Dockerfile, dependencies, and health endpoint
