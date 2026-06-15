from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List

from app.database import get_db
from app.models.order import Order, OrderItem
from app.models.cart import Cart
from app.models.products import Product
from app.models.vendor import Vendor
from app.schemas.order import OrderResponse, OrderStatusUpdate
from app.core.security import get_current_user
from app.core.rbac import (
    require_super_admin,
    require_vendor,
    require_customer,
    require_vendor_or_admin,
    require_roles
)
router = APIRouter(
    prefix="/orders",
    tags=["Orders"]
)


@router.post("/place", response_model=OrderResponse)
def place_order(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    # Get cart items
    cart_items = db.query(Cart).filter(Cart.user_id == current_user["id"]).all()

    if not cart_items:
        raise HTTPException(status_code=400, detail="Cart is empty")

    total_amount = 0
    order_items = []

    for item in cart_items:
        product = db.query(Product).filter(Product.id == item.product_id).first()

        if not product:
            raise HTTPException(status_code=404, detail=f"Product {item.product_id} not found")

        if product.stock < item.quantity:
            raise HTTPException(
                status_code=400,
                detail=f"Insufficient stock for {product.name}"
            )

        total_amount += product.price * item.quantity
        order_items.append({
            "product": product,
            "quantity": item.quantity,
            "price": product.price
        })

    # Create order
    new_order = Order(
        user_id=current_user["id"],
        total_amount=total_amount,
        status="Pending"
    )

    db.add(new_order)
    db.commit()
    db.refresh(new_order)

    # Create order items and reduce stock
    for item in order_items:
        order_item = OrderItem(
            order_id=new_order.id,
            product_id=item["product"].id,
            quantity=item["quantity"],
            price=item["price"]
        )
        db.add(order_item)

        # Reduce stock
        item["product"].stock -= item["quantity"]

    # Clear cart
    db.query(Cart).filter(Cart.user_id == current_user["id"]).delete()

    db.commit()
    db.refresh(new_order)

    return new_order


@router.get("/my-orders", response_model=List[OrderResponse])
def get_my_orders(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    orders = db.query(Order).filter(Order.user_id == current_user["id"]).all()
    if not orders:
        return []
    return orders


@router.get("/{order_id}", response_model=OrderResponse)
def get_order(
    order_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    order = db.query(Order).filter(
        Order.id == order_id,
        Order.user_id == current_user["id"]
    ).first()

    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return order


@router.put("/{order_id}/cancel")
def cancel_order(
    order_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    order = db.query(Order).filter(
        Order.id == order_id,
        Order.user_id == current_user["id"]
    ).first()

    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    if order.status != "Pending":
        raise HTTPException(
            status_code=400,
            detail=f"Cannot cancel order with status: {order.status}"
        )

    # Restore stock
    for item in order.items:
        product = db.query(Product).filter(Product.id == item.product_id).first()
        if product:
            product.stock += item.quantity

    order.status = "Cancelled"
    db.commit()
    return {"message": "Order cancelled successfully"}


@router.get("/vendor/orders")
def get_vendor_orders(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    if current_user["role"] != "Vendor":
        raise HTTPException(status_code=403, detail="Only Vendors can view their orders")

    vendor = db.query(Vendor).filter(Vendor.user_id == current_user["id"]).first()
    if not vendor:
        raise HTTPException(status_code=404, detail="Vendor profile not found")

    # Get all order items for this vendor's products
    vendor_products = db.query(Product).filter(Product.vendor_id == vendor.id).all()
    product_ids = [p.id for p in vendor_products]

    order_items = db.query(OrderItem).filter(
        OrderItem.product_id.in_(product_ids)
    ).all()

    result = []
    for item in order_items:
        order = db.query(Order).filter(Order.id == item.order_id).first()
        product = db.query(Product).filter(Product.id == item.product_id).first()
        result.append({
            "order_id": item.order_id,
            "product_name": product.name,
            "quantity": item.quantity,
            "price": item.price,
            "order_status": order.status,
            "order_date": order.created_at
        })

    return result


@router.put("/{order_id}/status")
def update_order_status(
    order_id: int,
    status_data: OrderStatusUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    if current_user["role"] not in ["Admin", "Vendor"]:
        raise HTTPException(status_code=403, detail="Not authorized")

    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    valid_statuses = ["Pending", "Processing", "Shipped", "Delivered", "Cancelled"]
    if status_data.status not in valid_statuses:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid status. Valid options: {valid_statuses}"
        )

    order.status = status_data.status
    db.commit()
    return {"message": f"Order status updated to {status_data.status}"}