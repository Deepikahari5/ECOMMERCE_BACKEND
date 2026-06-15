from pydantic import BaseModel
from typing import Optional
from datetime import datetime

class InventoryCreate(BaseModel):
    product_id: int
    quantity: int
    low_stock_threshold: Optional[int] = 10

class InventoryUpdate(BaseModel):
    quantity: Optional[int] = None
    low_stock_threshold: Optional[int] = None

class InventoryResponse(BaseModel):
    id: int
    product_id: int
    quantity: int
    low_stock_threshold: int
    last_updated: datetime
    is_low_stock: bool = False

    class Config:
        from_attributes = True