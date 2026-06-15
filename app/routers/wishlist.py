from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List

from app.database import get_db
from app.models.wishlist import Wishlist
from app.models.products import Product
from app.models.cart import Cart
from app.schemas.wishlist import WishlistAdd, WishlistResponse
from app.core.security import get_current_user
from app.core.rbac import (
    require_super_admin,
    require_vendor,
    require_customer,
    require_vendor_or_admin,
    require_roles
)
router = APIRouter(
    prefix="/wishlist",
    tags=["Wishlist"]
)


@router.post("/", response_model=WishlistResponse)
def add_to_wishlist(
    wishlist_data: WishlistAdd,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    # Check product exists
    product = db.query(Product).filter(
        Product.id == wishlist_data.product_id
    ).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    # Check already in wishlist
    existing = db.query(Wishlist).filter(
        Wishlist.user_id == current_user["id"],
        Wishlist.product_id == wishlist_data.product_id
    ).first()

    if existing:
        raise HTTPException(
            status_code=400,
            detail="Product already in wishlist"
        )

    new_wishlist = Wishlist(
        user_id=current_user["id"],
        product_id=wishlist_data.product_id
    )

    db.add(new_wishlist)
    db.commit()
    db.refresh(new_wishlist)

    new_wishlist.product_name = product.name
    new_wishlist.product_price = product.price

    return new_wishlist


@router.get("/", response_model=List[WishlistResponse])
def get_wishlist(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    wishlist_items = db.query(Wishlist).filter(
        Wishlist.user_id == current_user["id"]
    ).all()

    if not wishlist_items:
        return []

    result = []
    for item in wishlist_items:
        product = db.query(Product).filter(
            Product.id == item.product_id
        ).first()
        item.product_name = product.name
        item.product_price = product.price
        result.append(item)

    return result


@router.delete("/{product_id}")
def remove_from_wishlist(
    product_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    wishlist_item = db.query(Wishlist).filter(
        Wishlist.user_id == current_user["id"],
        Wishlist.product_id == product_id
    ).first()

    if not wishlist_item:
        raise HTTPException(status_code=404, detail="Product not in wishlist")

    db.delete(wishlist_item)
    db.commit()
    return {"message": "Product removed from wishlist"}


@router.delete("/")
def clear_wishlist(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    db.query(Wishlist).filter(
        Wishlist.user_id == current_user["id"]
    ).delete()
    db.commit()
    return {"message": "Wishlist cleared"}


@router.post("/{product_id}/move-to-cart")
def move_to_cart(
    product_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    # Check in wishlist
    wishlist_item = db.query(Wishlist).filter(
        Wishlist.user_id == current_user["id"],
        Wishlist.product_id == product_id
    ).first()

    if not wishlist_item:
        raise HTTPException(status_code=404, detail="Product not in wishlist")

    # Check product stock
    product = db.query(Product).filter(Product.id == product_id).first()
    if product.stock < 1:
        raise HTTPException(status_code=400, detail="Product is out of stock")

    # Check already in cart
    existing_cart = db.query(Cart).filter(
        Cart.user_id == current_user["id"],
        Cart.product_id == product_id
    ).first()

    if existing_cart:
        existing_cart.quantity += 1
    else:
        new_cart = Cart(
            user_id=current_user["id"],
            product_id=product_id,
            quantity=1
        )
        db.add(new_cart)

    # Remove from wishlist
    db.delete(wishlist_item)
    db.commit()

    return {"message": "Product moved to cart successfully"}