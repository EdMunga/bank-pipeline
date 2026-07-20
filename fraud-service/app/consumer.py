import os
import json
import uuid
import logging
from datetime import datetime, timedelta

from confluent_kafka import Consumer, Producer
import redis as redis_client
from sqlalchemy import create_engine, text

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger("fraud-consumer")

KAFKA_BROKER = os.getenv("KAFKA_BROKER", "localhost:9092")
POSTGRES_URL = os.getenv(
    "POSTGRES_URL",
    "postgresql://bankuser:bankpass@localhost:5433/bankdb",
)
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379")

RAPID_TRANSFER_WINDOW_SECONDS = int(os.getenv("RAPID_TRANSFER_WINDOW", "60"))
RAPID_TRANSFER_LIMIT = int(os.getenv("RAPID_TRANSFER_LIMIT", "5"))
LARGE_TRANSFER_THRESHOLD = float(os.getenv("LARGE_TRANSFER_THRESHOLD", "100000"))
BALANCE_DRAIN_RATIO = float(os.getenv("BALANCE_DRAIN_RATIO", "0.9"))
DORMANT_DAYS = int(os.getenv("DORMANT_DAYS", "90"))


class FraudDetector:
    def __init__(self):
        self.consumer = Consumer({
            "bootstrap.servers": KAFKA_BROKER,
            "group.id": "fraud-detector",
            "auto.offset.reset": "earliest",
            "enable.auto.commit": True,
        })
        self.consumer.subscribe(["bank.deposits", "bank.transfers"])
        self.producer = Producer({
            "bootstrap.servers": KAFKA_BROKER,
        })
        self.redis = redis_client.from_url(REDIS_URL, decode_responses=True)
        self.db_engine = create_engine(POSTGRES_URL, pool_pre_ping=True)

    def _publish_alert(self, account_no: str, alert_type: str, risk_level: str, description: str, amount: float = 0.0):
        alert = {
            "event_id": str(uuid.uuid4()),
            "account_no": account_no,
            "alert_type": alert_type,
            "risk_level": risk_level,
            "description": description,
            "amount": amount,
            "timestamp": datetime.utcnow().isoformat() + "Z",
        }
        logger.warning("ALERT: %s — %s (%s)", alert_type, account_no, risk_level)
        self.producer.produce("bank.alerts", json.dumps(alert).encode("utf-8"))
        self.producer.flush()
        self._persist_alert(alert)
        # Publish to the notification topic so the notification-worker service
        # can pick it up and queue a BullMQ job for alerting
        self.producer.produce("bank.fraud.notifications", json.dumps(alert).encode("utf-8"))
        self.producer.flush()

    def _persist_alert(self, alert: dict):
        try:
            with self.db_engine.connect() as conn:
                conn.execute(
                    text("""
                        INSERT INTO fraud_alerts (id, account_no, alert_type, risk_level, description, created_at)
                        VALUES (:id, :account_no, :alert_type, :risk_level, :description, :created_at)
                    """),
                    {
                        "id": alert["event_id"],
                        "account_no": alert["account_no"],
                        "alert_type": alert["alert_type"],
                        "risk_level": alert["risk_level"],
                        "description": alert["description"],
                        "created_at": datetime.utcnow(),
                    },
                )
                conn.commit()
        except Exception as e:
            logger.error("Failed to persist alert: %s", e)

    def _get_balance(self, account_no: str) -> float | None:
        try:
            val = self.redis.get(f"balance:{account_no}")
            if val is not None:
                return float(val)
        except Exception:
            pass
        try:
            with self.db_engine.connect() as conn:
                row = conn.execute(
                    text("SELECT balance FROM accounts WHERE account_no = :a"),
                    {"a": account_no},
                ).fetchone()
                return float(row.balance) if row else None
        except Exception as e:
            logger.error("Balance lookup failed for %s: %s", account_no, e)
            return None

    def _check_large_transfer(self, event: dict, amount: float):
        if amount > LARGE_TRANSFER_THRESHOLD:
            self._publish_alert(
                account_no=event.get("from_account", event.get("account_no", "")),
                alert_type="LARGE_TRANSFER",
                risk_level="HIGH",
                description=f"Transfer of ${amount:,.2f} exceeds threshold of ${LARGE_TRANSFER_THRESHOLD:,.2f}",
                amount=amount,
            )

    def _check_rapid_transfers(self, account_no: str):
        key = f"fraud:{account_no}"
        pipe = self.redis.pipeline()
        now = datetime.utcnow().timestamp()
        pipe.zadd(key, {str(uuid.uuid4()): now})
        pipe.zremrangebyscore(key, "-inf", now - RAPID_TRANSFER_WINDOW_SECONDS)
        pipe.zcard(key)
        pipe.expire(key, RAPID_TRANSFER_WINDOW_SECONDS)
        _, _, count, _ = pipe.execute()

        if count > RAPID_TRANSFER_LIMIT:
            self._publish_alert(
                account_no=account_no,
                alert_type="RAPID_TRANSFERS",
                risk_level="HIGH",
                description=f"{count} transfers in {RAPID_TRANSFER_WINDOW_SECONDS}s exceeds limit of {RAPID_TRANSFER_LIMIT}",
                amount=0.0,
            )

    def _check_balance_drain(self, from_account: str, amount: float):
        balance = self._get_balance(from_account)
        if balance is not None and balance > 0 and amount / balance > BALANCE_DRAIN_RATIO:
            self._publish_alert(
                account_no=from_account,
                alert_type="BALANCE_DRAIN",
                risk_level="MEDIUM",
                description=f"Transfer of ${amount:,.2f} is {amount/balance*100:.1f}% of ${balance:,.2f} balance",
                amount=amount,
            )

    def _check_self_transfer(self, from_account: str, to_account: str, amount: float):
        if from_account == to_account:
            self._publish_alert(
                account_no=from_account,
                alert_type="SELF_TRANSFER",
                risk_level="LOW",
                description=f"Transfer from {from_account} to same account",
                amount=amount,
            )

    def _check_dormant_account(self, account_no: str, amount: float):
        try:
            with self.db_engine.connect() as conn:
                last_tx = conn.execute(
                    text("""
                        SELECT MAX(created_at) AS last_tx
                        FROM transactions
                        WHERE to_account = :a OR from_account = :a
                    """),
                    {"a": account_no},
                ).fetchone()

                if last_tx and last_tx.last_tx:
                    days_since = (datetime.utcnow() - last_tx.last_tx).days
                else:
                    days_since = DORMANT_DAYS + 1

                if days_since >= DORMANT_DAYS:
                    self._publish_alert(
                        account_no=account_no,
                        alert_type="DORMANT_ACCOUNT_ACTIVITY",
                        risk_level="HIGH",
                        description=f"Account {account_no} was dormant for {days_since} days, received ${amount:,.2f} deposit",
                        amount=amount,
                    )
        except Exception as e:
            logger.error("Dormant check failed for %s: %s", account_no, e)

    def process_deposit(self, event: dict):
        account_no = event.get("account_no", "")
        amount = float(event.get("amount", 0))
        self._check_dormant_account(account_no, amount)

    def process_transfer(self, event: dict):
        from_account = event.get("from_account", "")
        to_account = event.get("to_account", "")
        amount = float(event.get("amount", 0))

        self._check_large_transfer(event, amount)
        self._check_rapid_transfers(from_account)
        self._check_balance_drain(from_account, amount)
        self._check_self_transfer(from_account, to_account, amount)

    def run(self):
        logger.info("Fraud detector starting...")
        try:
            while True:
                msg = self.consumer.poll(1.0)
                if msg is None:
                    continue
                if msg.error():
                    logger.error("Kafka error: %s", msg.error())
                    continue

                try:
                    event = json.loads(msg.value().decode("utf-8"))
                    logger.debug("Received: %s — %s", msg.topic(), event.get("transaction_id", "?"))

                    if msg.topic() == "bank.deposits":
                        self.process_deposit(event)
                    elif msg.topic() == "bank.transfers":
                        self.process_transfer(event)
                except Exception as e:
                    logger.error("Error processing message from %s: %s", msg.topic(), e)
        except KeyboardInterrupt:
            logger.info("Shutting down fraud detector...")
        finally:
            self.consumer.close()
