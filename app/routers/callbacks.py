import json
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Payment, Wallet, LedgerEntry, GatewayEvent, OutboxEvent
from app.schemas import CallbackIn
from app.security import verify_gateway_signature

router = APIRouter(prefix="/api/payment-callback", tags=["Gateway callbacks"])


@router.post("")
async def payment_callback(
    request: Request,
    x_gateway_signature: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    raw_body = await request.body()
    if not verify_gateway_signature(raw_body, x_gateway_signature):
        raise HTTPException(status_code=401, detail="Invalid gateway signature")

    try:
        payload = CallbackIn.model_validate_json(raw_body)
    except Exception:
        raise HTTPException(status_code=422, detail="Invalid callback payload")

    try:
        # The unique gateway_event_id and ledger constraint are the final duplicate guards.
        duplicate = db.scalar(select(GatewayEvent).where(
            GatewayEvent.gateway_event_id == payload.gateway_event_id
        ))
        if duplicate:
            return {"message": "Callback already processed", "duplicate": True}

        payment = db.scalar(
            select(Payment).where(Payment.id == payload.payment_id).with_for_update()
        )
        if not payment:
            raise HTTPException(status_code=404, detail="Payment not found")

        db.add(GatewayEvent(
            gateway_event_id=payload.gateway_event_id,
            payment_id=payment.id,
        ))

        if payload.status == "success" and payment.status != "success":
            payment.status = "success"
            payment.gateway_reference = payload.gateway_reference

            wallet = db.scalar(
                select(Wallet).where(Wallet.customer_id == payment.customer_id).with_for_update()
            )
            if not wallet:
                wallet = Wallet(customer_id=payment.customer_id, balance_paise=0)
                db.add(wallet)
                db.flush()

            # One credit per payment is enforced by the database unique constraint.
            db.add(LedgerEntry(
                customer_id=payment.customer_id,
                payment_id=payment.id,
                amount_paise=payment.amount_paise,
                entry_type="credit",
            ))
            wallet.balance_paise += payment.amount_paise

            db.add(OutboxEvent(
                event_type="payment.succeeded",
                payload=json.dumps({"payment_id": payment.id, "customer_id": payment.customer_id}),
            ))
        elif payload.status == "failed" and payment.status == "pending":
            payment.status = "failed"

        db.commit()
        return {"message": "Callback processed", "duplicate": False, "payment_status": payment.status}
    except IntegrityError:
        db.rollback()
        return {"message": "Duplicate callback safely ignored", "duplicate": True}
    except Exception:
        db.rollback()
        raise
