from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Wallet
from app.security import require_api_key

router = APIRouter(prefix="/api/wallets", tags=["Wallets"], dependencies=[Depends(require_api_key)])


@router.get("/{customer_id}")
def get_wallet(customer_id: str, db: Session = Depends(get_db)):
    wallet = db.scalar(select(Wallet).where(Wallet.customer_id == customer_id))
    if not wallet:
        raise HTTPException(status_code=404, detail="Wallet not found")
    return {
        "customer_id": wallet.customer_id,
        "balance_paise": wallet.balance_paise,
        "balance_rupees": wallet.balance_paise / 100,
    }
