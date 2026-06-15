from pydantic import BaseModel, validator
from typing import Optional, List
from datetime import datetime

class ReviewCreate(BaseModel):
    product_id: int
    rating: int
    comment: Optional[str] = None

    @validator("rating")
    def rating_must_be_valid(cls, v):
        if v < 1 or v > 5:
            raise ValueError("Rating must be between 1 and 5")
        return v

class ReviewUpdate(BaseModel):
    rating: Optional[int] = None
    comment: Optional[str] = None

    @validator("rating")
    def rating_must_be_valid(cls, v):
        if v is not None and (v < 1 or v > 5):
            raise ValueError("Rating must be between 1 and 5")
        return v

class ReviewResponse(BaseModel):
    id: int
    user_id: int
    product_id: int
    rating: int
    comment: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True

class ProductRatingResponse(BaseModel):
    product_id: int
    total_reviews: int
    average_rating: float
    reviews: List[ReviewResponse] = []