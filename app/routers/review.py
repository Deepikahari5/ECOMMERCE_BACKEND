from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List

from app.database import get_db
from app.models.review import Review
from app.models.products import Product
from app.models.order import Order, OrderItem
from app.schemas.review import ReviewCreate, ReviewUpdate, ReviewResponse, ProductRatingResponse
from app.core.security import get_current_user
from app.core.rbac import (
    require_super_admin,
    require_vendor,
    require_customer,
    require_vendor_or_admin,
    require_roles
)
router = APIRouter(
    prefix="/reviews",
    tags=["Reviews & Ratings"]
)


@router.post("/", response_model=ReviewResponse)
def create_review(
    review_data: ReviewCreate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    # Check product exists
    product = db.query(Product).filter(
        Product.id == review_data.product_id
    ).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    # Check user has purchased the product
    purchased = db.query(OrderItem).join(Order).filter(
        Order.user_id == current_user["id"],
        OrderItem.product_id == review_data.product_id,
        Order.status.in_(["Delivered", "Processing"])
    ).first()

    if not purchased:
        raise HTTPException(
            status_code=403,
            detail="You can only review products you have purchased"
        )

    # Check already reviewed
    existing_review = db.query(Review).filter(
        Review.user_id == current_user["id"],
        Review.product_id == review_data.product_id
    ).first()

    if existing_review:
        raise HTTPException(
            status_code=400,
            detail="You have already reviewed this product"
        )

    new_review = Review(
        user_id=current_user["id"],
        product_id=review_data.product_id,
        rating=review_data.rating,
        comment=review_data.comment
    )

    db.add(new_review)
    db.commit()
    db.refresh(new_review)
    return new_review


@router.get("/product/{product_id}", response_model=ProductRatingResponse)
def get_product_reviews(
    product_id: int,
    db: Session = Depends(get_db)
):
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    reviews = db.query(Review).filter(
        Review.product_id == product_id
    ).all()

    total_reviews = len(reviews)
    average_rating = (
        round(sum(r.rating for r in reviews) / total_reviews, 1)
        if total_reviews > 0 else 0.0
    )

    return {
        "product_id": product_id,
        "total_reviews": total_reviews,
        "average_rating": average_rating,
        "reviews": reviews
    }


@router.get("/my-reviews", response_model=List[ReviewResponse])
def get_my_reviews(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    reviews = db.query(Review).filter(
        Review.user_id == current_user["id"]
    ).all()

    if not reviews:
        return []
    return reviews


@router.put("/{review_id}", response_model=ReviewResponse)
def update_review(
    review_id: int,
    review_data: ReviewUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    review = db.query(Review).filter(
        Review.id == review_id,
        Review.user_id == current_user["id"]
    ).first()

    if not review:
        raise HTTPException(status_code=404, detail="Review not found")

    if review_data.rating is not None:
        review.rating = review_data.rating
    if review_data.comment is not None:
        review.comment = review_data.comment

    db.commit()
    db.refresh(review)
    return review


@router.delete("/{review_id}")
def delete_review(
    review_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    review = db.query(Review).filter(
        Review.id == review_id
    ).first()

    if not review:
        raise HTTPException(status_code=404, detail="Review not found")

    # Only owner or admin can delete
    if review.user_id != current_user["id"] and current_user["role"] != "Admin":
        raise HTTPException(status_code=403, detail="Not authorized to delete this review")

    db.delete(review)
    db.commit()
    return {"message": "Review deleted successfully"}


@router.get("/top-rated")
def get_top_rated_products(
    db: Session = Depends(get_db)
):
    products = db.query(Product).all()

    result = []
    for product in products:
        reviews = db.query(Review).filter(
            Review.product_id == product.id
        ).all()

        if reviews:
            avg = round(sum(r.rating for r in reviews) / len(reviews), 1)
            result.append({
                "product_id": product.id,
                "product_name": product.name,
                "price": product.price,
                "total_reviews": len(reviews),
                "average_rating": avg
            })

    # Sort by highest rating
    result.sort(key=lambda x: x["average_rating"], reverse=True)
    return result