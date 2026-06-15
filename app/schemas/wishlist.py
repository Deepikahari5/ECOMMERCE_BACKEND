from pydantic import BaseModel
from typing import Optional
from datetime import datetime

class WishlistAdd(BaseModel):
    product_id: int

class WishlistResponse(BaseModel):
    id: int
    user_id: int
    product_id: int
    created_at: datetime
    product_name: Optional[str] = None
    product_price: Optional[float] = None

    class Config:
        from_attributes = True