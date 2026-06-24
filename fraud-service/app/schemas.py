from pydantic import BaseModel
from datetime import datetime
from typing import Optional


class DepositEvent(BaseModel):
    transaction_id: str
    type: str
    account_no: str
    amount: float
    timestamp: str


class TransferEvent(BaseModel):
    transaction_id: str
    type: str
    from_account: str
    to_account: str
    amount: float
    timestamp: str


class FraudAlertOut(BaseModel):
    event_id: str
    account_no: str
    alert_type: str
    risk_level: str
    description: str
    timestamp: str


class HealthCheck(BaseModel):
    status: str
    service: str
