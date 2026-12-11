from datetime import datetime, timezone
from fastapi import APIRouter, Depends
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Payment, Settlement
from app.security import require_api_key

router = APIRouter(prefix="/api/settlements", tags=["Settlements"], dependencies=[Depends(require_api_key)])


@router.post("/daily")
def create_daily_settlement(db: Session = Depends(get_db)):
    # This starter aggregates successful payments for the current UTC date.
    today = datetime.now(timezone.utc).date().isoformat()
    existing = db.scalar(select(Settlement).where(Settlement.settlement_date == today))
    if existing:
        return {
            "id": existing.id, "settlement_date": existing.settlement_date,
            "total_amount_paise": existing.total_amount_paise,
            "payment_count": existing.payment_count, "status": existing.status,
        }

    rows = db.execute(
        select(func.coalesce(func.sum(Payment.amount_paise), 0), func.count(Payment.id))
        .where(Payment.status == "success")
    ).one()
    settlement = Settlement(
        settlement_date=today,
        total_amount_paise=int(rows[0]),
        payment_count=int(rows[1]),
        status="created",
    )
    db.add(settlement)
    db.commit()
    db.refresh(settlement)
    return {
        "id": settlement.id, "settlement_date": settlement.settlement_date,
        "total_amount_paise": settlement.total_amount_paise,
        "payment_count": settlement.payment_count, "status": settlement.status,
    }
