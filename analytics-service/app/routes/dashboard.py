import httpx
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db import get_db
from app.schemas import (
    AccountSummary, TransactionSummary, DailyVolume,
    TopAccount, FraudAlert, RecentTransfer, CompleteDeposit,
    DepositRequest, TransferRequest, CreateAccountRequest,
    TransactionResponse, BalanceResponse, AccountCreatedResponse,
)

router = APIRouter(prefix="/dashboard", tags=["dashboard"])

# The API gateway handles Kafka publishing — we forward POST requests to it
API_GATEWAY = "http://api-gateway:3000"


# ─── EXISTING GET ENDPOINTS ───────────────────────────────────────────────────

@router.get("/accounts", response_model=AccountSummary)
def get_account_summary(db: Session = Depends(get_db)):
    try:
        result = db.execute(text("""
            SELECT
                COUNT(*)::int AS total_accounts,
                COALESCE(SUM(balance), 0) AS total_balance,
                COALESCE(AVG(balance), 0) AS average_balance
            FROM accounts
        """)).fetchone()
        return AccountSummary(
            total_accounts=result.total_accounts,
            total_balance=float(result.total_balance),
            average_balance=round(float(result.average_balance), 2),
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/transactions", response_model=TransactionSummary)
def get_transaction_summary(db: Session = Depends(get_db)):
    try:
        total   = db.execute(text("SELECT COUNT(*)::int AS cnt FROM transactions")).fetchone()
        deposits = db.execute(text("SELECT COUNT(*)::int AS cnt FROM transactions WHERE type = 'deposit'")).fetchone()
        transfers = db.execute(text("SELECT COUNT(*)::int AS cnt FROM transactions WHERE type = 'transfer'")).fetchone()
        failed  = db.execute(text("SELECT COUNT(*)::int AS cnt FROM transactions WHERE type = 'transfer' AND status != 'completed'")).fetchone()
        return TransactionSummary(
            total_transactions=total.cnt,
            deposits=deposits.cnt,
            transfers=transfers.cnt,
            failed_transfers=failed.cnt,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/volume", response_model=list[DailyVolume])
def get_daily_volume(db: Session = Depends(get_db)):
    try:
        rows = db.execute(text("""
            SELECT DATE(created_at) AS date, COALESCE(SUM(amount), 0) AS amount
            FROM transactions WHERE status = 'completed'
            GROUP BY DATE(created_at) ORDER BY date ASC
        """)).fetchall()
        return [DailyVolume(date=row.date, amount=float(row.amount)) for row in rows]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/top-accounts", response_model=list[TopAccount])
def get_top_accounts(db: Session = Depends(get_db)):
    try:
        rows = db.execute(text("""
            SELECT account_no, owner_name, balance FROM accounts
            ORDER BY balance DESC LIMIT 10
        """)).fetchall()
        return [TopAccount(account_no=r.account_no, owner_name=r.owner_name, balance=float(r.balance)) for r in rows]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/recent-transfers", response_model=list[RecentTransfer])
def get_recent_transfers(db: Session = Depends(get_db)):
    try:
        rows = db.execute(text("""
            SELECT transaction_id, type, from_account, to_account, amount, status, created_at
            FROM transactions
            WHERE type = 'transfer'
            ORDER BY created_at DESC
            LIMIT 20
        """)).fetchall()
        return [
            RecentTransfer(
                transaction_id=r.transaction_id,
                type=r.type,
                from_account=r.from_account,
                to_account=r.to_account,
                amount=float(r.amount),
                status=r.status,
                created_at=r.created_at.isoformat(),
            ) for r in rows
        ]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/complete-deposits", response_model=list[CompleteDeposit])
def get_complete_deposits(db: Session = Depends(get_db)):
    try:
        rows = db.execute(text("""
            SELECT transaction_id, to_account AS account_no, amount, status, created_at
            FROM transactions
            WHERE type = 'deposit' AND status = 'completed'
            ORDER BY created_at DESC
            LIMIT 20
        """)).fetchall()
        return [
            CompleteDeposit(
                transaction_id=r.transaction_id,
                account_no=r.account_no,
                amount=float(r.amount),
                status=r.status,
                created_at=r.created_at.isoformat(),
            ) for r in rows
        ]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/alerts", response_model=list[FraudAlert])
def get_fraud_alerts(db: Session = Depends(get_db)):
    try:
        rows = db.execute(text("""
            SELECT id, account_no, alert_type, risk_level, description, created_at
            FROM fraud_alerts ORDER BY created_at DESC LIMIT 100
        """)).fetchall()
        return [
            FraudAlert(
                id=str(r.id), account_no=r.account_no,
                alert_type=r.alert_type, risk_level=r.risk_level,
                description=r.description, created_at=r.created_at.isoformat(),
            ) for r in rows
        ]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/balance/{account_no}", response_model=BalanceResponse)
def get_balance(account_no: str, db: Session = Depends(get_db)):
    try:
        row = db.execute(
            text("SELECT account_no, owner_name, balance FROM accounts WHERE account_no = :a"),
            {"a": account_no}
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail=f"Account {account_no} not found")
        return BalanceResponse(account_no=row.account_no, owner_name=row.owner_name, balance=float(row.balance))
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ─── NEW POST ENDPOINTS ───────────────────────────────────────────────────────

@router.post("/deposit", response_model=TransactionResponse)
async def post_deposit(body: DepositRequest):
    """
    Send a deposit through the pipeline.
    Forwards to the API gateway which publishes to Kafka.
    The deposit consumer then processes it asynchronously.
    """
    async with httpx.AsyncClient() as client:
        try:
            resp = await client.post(
                f"{API_GATEWAY}/deposit",
                json={"account_no": body.account_no, "amount": body.amount},
                timeout=5.0,
            )
            if resp.status_code != 202:
                raise HTTPException(status_code=resp.status_code, detail=resp.text)
            data = resp.json()
            return TransactionResponse(
                message=data.get("message", "Deposit queued"),
                transaction_id=data.get("transaction_id", ""),
            )
        except httpx.RequestError as e:
            raise HTTPException(status_code=503, detail=f"API Gateway unreachable: {str(e)}")


@router.post("/transfer", response_model=TransactionResponse)
async def post_transfer(body: TransferRequest):
    """
    Send a transfer through the pipeline.
    Forwards to the API gateway which publishes to Kafka.
    The transfer consumer validates balance and processes asynchronously.
    """
    if body.from_account == body.to_account:
        raise HTTPException(status_code=400, detail="Cannot transfer to the same account")
    async with httpx.AsyncClient() as client:
        try:
            resp = await client.post(
                f"{API_GATEWAY}/transfer",
                json={
                    "from_account": body.from_account,
                    "to_account": body.to_account,
                    "amount": body.amount,
                },
                timeout=5.0,
            )
            if resp.status_code != 202:
                raise HTTPException(status_code=resp.status_code, detail=resp.text)
            data = resp.json()
            return TransactionResponse(
                message=data.get("message", "Transfer queued"),
                transaction_id=data.get("transaction_id", ""),
            )
        except httpx.RequestError as e:
            raise HTTPException(status_code=503, detail=f"API Gateway unreachable: {str(e)}")


@router.post("/accounts", response_model=AccountCreatedResponse)
def create_account(body: CreateAccountRequest, db: Session = Depends(get_db)):
    """
    Create a new bank account directly in the database.
    """
    try:
        existing = db.execute(
            text("SELECT id FROM accounts WHERE account_no = :a"),
            {"a": body.account_no}
        ).fetchone()
        if existing:
            raise HTTPException(status_code=409, detail=f"Account {body.account_no} already exists")

        db.execute(
            text("""
                INSERT INTO accounts (account_no, owner_name, balance)
                VALUES (:account_no, :owner_name, :balance)
            """),
            {"account_no": body.account_no, "owner_name": body.owner_name, "balance": body.initial_balance},
        )
        db.commit()
        return AccountCreatedResponse(
            message="Account created successfully",
            account_no=body.account_no,
            owner_name=body.owner_name,
            balance=body.initial_balance,
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))