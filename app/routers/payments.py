from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
import json

from app.database import get_db
from app.models import Payment, OutboxEvent
from app.schemas import PaymentCreate, PaymentOut
from app.security import require_api_key

router = APIRouter(prefix="/api/payments", tags=["Payments"])


@router.post("", response_model=PaymentOut, dependencies=[Depends(require_api_key)])
def create_payment(
    body: PaymentCreate,
    idempotency_key: str = Header(alias="Idempotency-Key"),
    db: Session = Depends(get_db),
):
    if not idempotency_key.strip():
        raise HTTPException(status_code=400, detail="Idempotency-Key cannot be empty")

    existing = db.scalar(select(Payment).where(Payment.idempotency_key == idempotency_key))
    if existing:
        if existing.customer_id != body.customer_id or existing.amount_paise != body.amount_paise:
            raise HTTPException(status_code=409, detail="Idempotency key was already used for different payment data")
        return existing

    payment = Payment(
        customer_id=body.customer_id,
        amount_paise=body.amount_paise,
        currency=body.currency.upper(),
        idempotency_key=idempotency_key,
    )
    try:
        db.add(payment)
        db.flush()
        db.add(OutboxEvent(
            event_type="payment.created",
            payload=json.dumps({"payment_id": payment.id, "amount_paise": payment.amount_paise}),
        ))
        db.commit()
        db.refresh(payment)
        return payment
    except IntegrityError:
        db.rollback()
        existing = db.scalar(select(Payment).where(Payment.idempotency_key == idempotency_key))
        if existing:
            return existing
        raise HTTPException(status_code=409, detail="Could not create payment due to a concurrent request")
