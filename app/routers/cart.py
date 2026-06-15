from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List

from app.database import get_db
from app.models.cart import Cart
from app.models.products import Product
from app.schemas.cart import CartAdd
from app.core.security import get_current_user
from app.core.rbac import (
    require_super_admin,
    require_vendor,
    require_customer,
    require_vendor_or_admin,
    require_roles
)
router = APIRouter(
    prefix="/cart",
    tags=["Cart"]
)


@router.post("/")
def add_to_cart(
    cart_data: CartAdd,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    
    product = db.query(Product).filter(Product.id == cart_data.product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    
    if product.stock < cart_data.quantity:
        raise HTTPException(status_code=400, detail=f"Only {product.stock} items in stock")

    
    existing = db.query(Cart).filter(
        Cart.user_id == current_user["id"],
        Cart.product_id == cart_data.product_id
    ).first()

    if existing:
      
        existing.quantity += cart_data.quantity
        db.commit()
        db.refresh(existing)
        return {"message": "Cart updated", "quantity": existing.quantity}

    
    new_cart = Cart(
        user_id=current_user["id"],
        product_id=cart_data.product_id,
        quantity=cart_data.quantity
    )

    db.add(new_cart)
    db.commit()
    db.refresh(new_cart)
    return {"message": "Product added to cart"}


@router.get("/")
def view_cart(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    cart_items = db.query(Cart).filter(Cart.user_id == current_user["id"]).all()

    if not cart_items:
        return {"message": "Cart is empty", "items": [], "total": 0}

    result = []
    total = 0

    for item in cart_items:
        product = db.query(Product).filter(Product.id == item.product_id).first()
        item_total = product.price * item.quantity
        total += item_total
        result.append({
            "cart_id": item.id,
            "product_id": product.id,
            "product_name": product.name,
            "price": product.price,
            "quantity": item.quantity,
            "item_total": item_total
        })

    return {"items": result, "grand_total": total}


@router.put("/{cart_id}")
def update_cart_quantity(
    cart_id: int,
    quantity: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    cart_item = db.query(Cart).filter(
        Cart.id == cart_id,
        Cart.user_id == current_user["id"]
    ).first()

    if not cart_item:
        raise HTTPException(status_code=404, detail="Cart item not found")

    if quantity <= 0:
        db.delete(cart_item)
        db.commit()
        return {"message": "Item removed from cart"}

    cart_item.quantity = quantity
    db.commit()
    db.refresh(cart_item)
    return {"message": "Quantity updated", "quantity": cart_item.quantity}


@router.delete("/{cart_id}")
def remove_from_cart(
    cart_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    cart_item = db.query(Cart).filter(
        Cart.id == cart_id,
        Cart.user_id == current_user["id"]
    ).first()

    if not cart_item:
        raise HTTPException(status_code=404, detail="Cart item not found")

    db.delete(cart_item)
    db.commit()
    return {"message": "Item removed from cart"}


@router.delete("/")
def clear_cart(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    db.query(Cart).filter(Cart.user_id == current_user["id"]).delete()
    db.commit()
    return {"message": "Cart cleared"}