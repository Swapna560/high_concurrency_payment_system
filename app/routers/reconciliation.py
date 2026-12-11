from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Payment
from app.security import require_api_key

router = APIRouter(prefix="/api/reconciliation", tags=["Reconciliation"], dependencies=[Depends(require_api_key)])


class GatewayRecord(BaseModel):
    payment_id: int
    amount_paise: int = Field(gt=0)
    status: str


class ReconciliationRequest(BaseModel):
    gateway_records: list[GatewayRecord]


@router.post("/compare")
def compare_gateway_records(body: ReconciliationRequest, db: Session = Depends(get_db)):
    differences = []
    for record in body.gateway_records:
        payment = db.scalar(select(Payment).where(Payment.id == record.payment_id))
        if not payment:
            differences.append({"payment_id": record.payment_id, "issue": "missing_in_internal_database"})
            continue
        if payment.amount_paise != record.amount_paise:
            differences.append({"payment_id": record.payment_id, "issue": "amount_mismatch"})
        if payment.status != record.status:
            differences.append({
                "payment_id": record.payment_id,
                "issue": "status_mismatch",
                "internal_status": payment.status,
                "gateway_status": record.status,
            })
    return {"matched": len(differences) == 0, "difference_count": len(differences), "differences": differences}
