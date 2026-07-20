from pydantic import BaseModel, Field
from datetime import date
from typing import Optional


# ─── EXISTING READ SCHEMAS ────────────────────────────────────────────────────

class AccountSummary(BaseModel):
    total_accounts: int
    total_balance: float
    average_balance: float


class TransactionSummary(BaseModel):
    total_transactions: int
    deposits: int
    transfers: int
    failed_transfers: int


class DailyVolume(BaseModel):
    date: date
    amount: float


class TopAccount(BaseModel):
    account_no: str
    owner_name: str
    balance: float


class FraudAlert(BaseModel):
    id: str
    account_no: str
    alert_type: str
    risk_level: str
    description: str
    created_at: str


class HealthCheck(BaseModel):
    status: str
    service: str


# ─── NEW POST REQUEST SCHEMAS ─────────────────────────────────────────────────

class DepositRequest(BaseModel):
    account_no: str = Field(..., example="ACC-001")
    amount: float = Field(..., gt=0, example=500.00)


class TransferRequest(BaseModel):
    from_account: str = Field(..., example="ACC-001")
    to_account: str = Field(..., example="ACC-002")
    amount: float = Field(..., gt=0, example=200.00)


class CreateAccountRequest(BaseModel):
    account_no: str = Field(..., example="ACC-004")
    owner_name: str = Field(..., example="David Mensah")
    initial_balance: float = Field(default=0.00, ge=0, example=1000.00)


# ─── NEW POST RESPONSE SCHEMAS ────────────────────────────────────────────────

class TransactionResponse(BaseModel):
    message: str
    transaction_id: str


class BalanceResponse(BaseModel):
    account_no: str
    owner_name: str
    balance: float


class AccountCreatedResponse(BaseModel):
    message: str
    account_no: str
    owner_name: str
    balance: float


class RecentTransfer(BaseModel):
    transaction_id: str
    type: str
    from_account: Optional[str] = None
    to_account: str
    amount: float
    status: str
    created_at: str


class CompleteDeposit(BaseModel):
    transaction_id: str
    account_no: str
    amount: float
    status: str
    created_at: str