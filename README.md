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

                              Dashboard (UI) ◀──── Analytics Service
                                     │
                                     ├── FinanceGPT (AI assistant)
                                     │       └── FinanceGPT UI (chat widget)
                                     │
                                     └── Notification Worker (BullMQ)
                                          ├── Fraud notifications
                                          ├── Large transaction alerts
                                          └── Daily summary reports
```

- **API Gateway** — Express server that validates requests and publishes events to Kafka
- **Deposit Consumer** — Listens to `bank.deposits`, updates balance in Redis + PostgreSQL
- **Transfer Consumer** — Listens to `bank.transfers`, performs atomic debit/credit with idempotency checks
- **Fraud Detection Service** — Consumes all events, applies 5 fraud rules, publishes alerts to `bank.alerts`
- **Analytics Service** — FastAPI dashboard with account/transaction/volume/fraud endpoints
- **Dashboard (UI)** — FastAPI-powered HTML dashboard with live stats, transaction forms, and FinanceGPT chat widget
- **FinanceGPT** — AI-powered natural-language query assistant for the bank pipeline database (powered by Groq)
- **FinanceGPT UI** — Standalone chat interface for FinanceGPT with suggested prompts
- **Notification Worker** — BullMQ-based worker processing fraud notifications, large transaction alerts, and daily summary reports
- **PostgreSQL** — Source of truth for accounts, transactions, and fraud alerts
- **Redis** — Fast balance cache, fraud detection counters with TTL expiry, and BullMQ queue backend
- **Kafka** — Durable event broker ensuring at-least-once delivery

## Quick Start

```bash
docker compose up --build
```

This starts all services: Zookeeper, Kafka, Redis, PostgreSQL, API Gateway, both consumers, Fraud Detection Service, Analytics Service, Dashboard UI, FinanceGPT, FinanceGPT UI, and Notification Worker.

Seed data (3 accounts) is loaded automatically on first database startup.

## API Endpoints

### API Gateway (port 3001 — maps to internal port 3000)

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
| `GET` | `/dashboard/recent-transfers` | Most recent transfers |
| `GET` | `/dashboard/complete-deposits` | Completed deposits |
| `GET` | `/dashboard/balance/{account_no}` | Account balance from PostgreSQL |
| `POST` | `/dashboard/deposit` | Submit a deposit via dashboard |
| `POST` | `/dashboard/transfer` | Submit a transfer via dashboard |
| `POST` | `/dashboard/accounts` | Create a new account |

### Fraud Detection Service (port 8001)

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/health` | Health check |

### FinanceGPT (port 5001)

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/health` | Health check |
| `POST` | `/chat` | Send a natural-language question about bank data |
| `GET` | `/suggestions` | Get suggested questions |

### FinanceGPT UI (port 5002)

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/` | FinanceGPT chat interface (HTML page with suggested prompt chips) |

### Dashboard UI (port 4000)

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/` | Full banking dashboard with real-time stats, transaction forms, and embedded FinanceGPT chat widget |

### Notification Worker — Bull Board (port 3002)

| Path | Description |
|------|-------------|
| `/admin/queues` | BullMQ queue management dashboard (fraud-notifications, transaction-alerts, daily-reports) |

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

# FinanceGPT: ask a question
curl -X POST http://localhost:5001/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "What is the balance of ACC-001?"}'

# FinanceGPT: get suggestions
curl http://localhost:5001/suggestions

# Bull Board: queue management
open http://localhost:3002/admin/queues
```

## Project Structure

```
bank-pipeline/
├── api-gateway/                     # Express REST API (internal port 3000)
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
├── fraud-service/                   # Fraud detection engine (port 8001)
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py
│   │   ├── consumer.py
│   │   ├── db.py
│   │   └── schemas.py
│   ├── Dockerfile
│   └── requirements.txt
├── dashboard/                       # Full HTML dashboard UI (port 4000)
│   ├── main.py
│   └── Dockerfile
├── finance-gpt/                     # AI-powered query assistant (port 5001)
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py
│   │   ├── agent.py
│   │   ├── database.py
│   │   └── schema.py
│   ├── Dockerfile
│   └── requirements.txt
├── finance-gpt-ui/                  # Standalone chat interface (port 5002)
│   ├── main.py
│   └── Dockerfile
├── notification-worker/             # BullMQ notification service (port 3002)
│   ├── src/
│   │   ├── index.js
│   │   ├── workers.js
│   │   ├── queues.js
│   │   ├── dashboard.js
│   │   └── scheduler.js
│   ├── Dockerfile
│   └── package.json
├── db/
│   └── init.sql                     # Schema + fraud_alerts + seed data
├── docker-compose.yml               # All services orchestration
├── .gitignore
├── generate-test-data.ps1           # Test data generation script
├── test-bull-board.ps1              # Bull Board test script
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
| `bank.alerts` | Fraud Detection | Analytics Service, external systems |
| `bank.fraud.notifications` | Fraud Detection | Notification Worker |

## Notification Worker (BullMQ)

The notification worker uses BullMQ with Redis as the queue backend. It provides:

### Queues

| Queue | Purpose | Workers |
|-------|---------|---------|
| `fraud-notifications` | Processes fraud alerts with simulated email/SMS notifications | 5 concurrent workers |
| `transaction-alerts` | Processes large transaction alerts ($10k+) | 5 concurrent workers |
| `daily-reports` | Generates daily summary reports (scheduled at midnight via cron) | 5 concurrent workers |

### Bull Board Dashboard

The Bull Board UI is available at `http://localhost:3002/admin/queues` for monitoring queue state, retrying failed jobs, and inspecting job data.

### Scheduler

A daily report job is scheduled via cron (`0 0 * * *`) and also triggers immediately on startup for demonstration.

## Key Design Decisions

- **Idempotency**: Every transaction has a UUID; duplicate Kafka messages are detected and skipped
- **Atomic transfers**: PostgreSQL transactions (BEGIN/COMMIT/ROLLBACK) ensure money is never lost or created
- **Cache-aside**: Redis is checked first for balances; on miss, PostgreSQL is queried and the cache is populated
- **Audit trail**: All operations — including failed transfers — are recorded in the `transactions` table
- **Fraud detection via Redis counters**: Rapid transfer detection uses Redis sorted sets with TTL expiry
- **Configurable thresholds**: All fraud rule parameters are set via environment variables
- **Microservice isolation**: Each service has its own Dockerfile, dependencies, and health endpoint
- **FinanceGPT**: AI-powered natural-language queries powered by Groq, the full banking schema is exposed to the LLM for contextual question answering
- **BullMQ job queues**: Reliable background job processing with automatic retries, concurrency control, and a real-time monitoring UI
