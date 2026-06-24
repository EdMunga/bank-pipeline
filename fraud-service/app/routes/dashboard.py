from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import text
from app.db import get_db

router = APIRouter(prefix="/dashboard")


@router.get("/alerts")
def get_alerts(db: Session = Depends(get_db)):
    result = db.execute(text("""
        SELECT id, account_no, alert_type, risk_level, description, created_at
        FROM fraud_alerts
        ORDER BY created_at DESC
        LIMIT 100
    """))
    rows = result.fetchall()
    return [
        {
            "id": str(row.id),
            "account_no": row.account_no,
            "alert_type": row.alert_type,
            "risk_level": row.risk_level,
            "description": row.description,
            "created_at": str(row.created_at),
        }
        for row in rows
    ]