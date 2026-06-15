from pydantic import BaseModel

class CartAdd(BaseModel):
    product_id: int
    quantity: int = 1

class CartResponse(BaseModel):
    id: int
    product_id: int
    quantity: int
    product_name: str
    product_price: float
    total_price: float

    class Config:
        from_attributes = True