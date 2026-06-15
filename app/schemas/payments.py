from pydantic import BaseModel
from typing import Optional
from datetime import datetime

class PaymentCreate(BaseModel):
    order_id: int
    payment_method: str  # "Card", "UPI", "NetBanking", "COD"

class PaymentResponse(BaseModel):
    id: int
    order_id: int
    user_id: int
    amount: float
    payment_method: str
    payment_status: str
    transaction_id: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True