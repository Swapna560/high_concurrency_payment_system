from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
import json

from app.database import get_db
from app.models import Payment, Wallet, Refund, LedgerEntry, OutboxEvent
from app.schemas import RefundCreate, RefundOut
from app.security import require_api_key

router = APIRouter(prefix="/api/refunds", tags=["Refunds"])


@router.post("", response_model=RefundOut, dependencies=[Depends(require_api_key)])
def create_refund(
    body: RefundCreate,
    idempotency_key: str = Header(alias="Idempotency-Key"),
    db: Session = Depends(get_db),
):
    previous = db.scalar(select(Refund).where(Refund.idempotency_key == idempotency_key))
    if previous:
        if previous.payment_id != body.payment_id or previous.amount_paise != body.amount_paise:
            raise HTTPException(status_code=409, detail="Idempotency key reused with different refund details")
        return previous

    payment = db.scalar(select(Payment).where(Payment.id == body.payment_id).with_for_update())
    if not payment or payment.status != "success":
        raise HTTPException(status_code=400, detail="Only successful payments can be refunded")

    already_refunded = db.scalar(
        select(func.coalesce(func.sum(Refund.amount_paise), 0))
        .where(Refund.payment_id == payment.id)
    )
    if already_refunded + body.amount_paise > payment.amount_paise:
        raise HTTPException(status_code=400, detail="Refund amount exceeds the captured payment amount")

    wallet = db.scalar(
        select(Wallet).where(Wallet.customer_id == payment.customer_id).with_for_update()
    )
    if not wallet or wallet.balance_paise < body.amount_paise:
        raise HTTPException(status_code=400, detail="Insufficient wallet balance for this refund")

    refund = Refund(
        payment_id=payment.id,
        amount_paise=body.amount_paise,
        idempotency_key=idempotency_key,
        status="completed",
    )
    try:
        db.add(refund)
        wallet.balance_paise -= body.amount_paise
        db.add(LedgerEntry(
            customer_id=payment.customer_id,
            payment_id=payment.id,
            amount_paise=-body.amount_paise,
            entry_type=f"refund-{idempotency_key[:10]}",
        ))
        db.add(OutboxEvent(
            event_type="refund.completed",
            payload=json.dumps({"payment_id": payment.id, "amount_paise": body.amount_paise}),
        ))
        db.commit()
        db.refresh(refund)
        return refund
    except IntegrityError:
        db.rollback()
        existing = db.scalar(select(Refund).where(Refund.idempotency_key == idempotency_key))
        if existing:
            return existing
        raise HTTPException(status_code=409, detail="Refund conflicted with another request")
