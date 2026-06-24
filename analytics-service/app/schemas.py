from pydantic import BaseModel
from datetime import date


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


class DepositRequest(BaseModel):
    account_no: str
    amount: float


class TransferRequest(BaseModel):
    from_account: str
    to_account: str
    amount: float


class CreateAccountRequest(BaseModel):
    account_no: str
    owner_name: str
    initial_balance: float = 0.0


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
    from_account: str | None
    to_account: str
    amount: float
    status: str
    created_at: str
