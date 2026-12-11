from pydantic import BaseModel, Field, ConfigDict


class PaymentCreate(BaseModel):
    customer_id: str = Field(min_length=1, max_length=100)
    amount_paise: int = Field(gt=0, description="Amount in paise; ₹500 is 50000")
    currency: str = Field(default="INR", min_length=3, max_length=3)


class PaymentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    customer_id: str
    amount_paise: int
    currency: str
    status: str
    gateway_reference: str | None = None


class CallbackIn(BaseModel):
    gateway_event_id: str
    payment_id: int
    status: str = Field(pattern="^(success|failed)$")
    gateway_reference: str | None = None


class RefundCreate(BaseModel):
    payment_id: int
    amount_paise: int = Field(gt=0)


class RefundOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    payment_id: int
    amount_paise: int
    status: str


class SettlementOut(BaseModel):
    id: int
    settlement_date: str
    total_amount_paise: int
    payment_count: int
    status: str
