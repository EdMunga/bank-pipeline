import os
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

POSTGRES_URL = os.getenv(
    "POSTGRES_URL",
    "postgresql://bankuser:bankpass@postgres:5432/bankdb"
)

engine = create_engine(POSTGRES_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine)


def get_db_session():
    return SessionLocal()


def run_query(sql: str) -> list[dict]:
    with engine.connect() as conn:
        result = conn.execute(text(sql))
        rows = result.fetchall()
        cols = result.keys()
        return [dict(zip(cols, row)) for row in rows]


def get_schema() -> str:
    return """
    DATABASE SCHEMA — Bank Pipeline

    TABLE: accounts
      - id          SERIAL PRIMARY KEY
      - account_no  VARCHAR(20) UNIQUE  — e.g. ACC-001
      - owner_name  VARCHAR(100)
      - balance     NUMERIC(15,2)
      - created_at  TIMESTAMP

    TABLE: transactions
      - id              SERIAL PRIMARY KEY
      - transaction_id  VARCHAR(50) UNIQUE  — UUID
      - type            VARCHAR(20)  — 'deposit' or 'transfer'
      - from_account    VARCHAR(20)  — NULL for deposits
      - to_account      VARCHAR(20)
      - amount          NUMERIC(15,2)
      - status          VARCHAR(50)  — 'completed', 'insufficient_funds', etc
      - created_at      TIMESTAMP

    TABLE: fraud_alerts
      - id          UUID PRIMARY KEY
      - account_no  VARCHAR(20)
      - alert_type  VARCHAR(50)  — LARGE_TRANSFER, BALANCE_DRAIN, RAPID_TRANSFERS, etc
      - risk_level  VARCHAR(20)  — HIGH, MEDIUM, LOW
      - description TEXT
      - created_at  TIMESTAMP

    IMPORTANT RULES FOR QUERIES:
    - Always use LIMIT to avoid returning too many rows (max 50)
    - Use DATE(created_at) for date comparisons
    - Use CURRENT_DATE for today
    - from_account is NULL for deposits — always check type when filtering
    - status = 'completed' for successful transactions
    """
