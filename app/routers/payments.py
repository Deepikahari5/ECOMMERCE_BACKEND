from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List
import uuid

from app.database import get_db
from app.models.payments import Payment
from app.models.order import Order
from app.schemas.payments import PaymentCreate, PaymentResponse
from app.core.rbac import (
    require_super_admin,
    require_vendor,
    require_customer,
    require_vendor_or_admin,
    require_roles
)
from app.core.security import get_current_user

router = APIRouter(
    prefix="/payments",
    tags=["Payments"]
)


@router.post("/", response_model=PaymentResponse)
def make_payment(
    payment_data: PaymentCreate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    # Check order exists and belongs to user
    order = db.query(Order).filter(
        Order.id == payment_data.order_id,
        Order.user_id == current_user["id"]
    ).first()

    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    if order.status == "Cancelled":
        raise HTTPException(status_code=400, detail="Cannot pay for cancelled order")

    # Check if already paid
    existing_payment = db.query(Payment).filter(
        Payment.order_id == payment_data.order_id,
        Payment.payment_status == "Success"
    ).first()

    if existing_payment:
        raise HTTPException(status_code=400, detail="Order already paid")

    # Validate payment method
    valid_methods = ["Card", "UPI", "NetBanking", "COD"]
    if payment_data.payment_method not in valid_methods:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid payment method. Valid options: {valid_methods}"
        )

    # Simulate payment — in production integrate Razorpay/Stripe here
    if payment_data.payment_method == "COD":
        payment_status = "Pending"
        transaction_id = None
    else:
        payment_status = "Success"
        transaction_id = str(uuid.uuid4())  # Simulated transaction ID

    # Create payment record
    new_payment = Payment(
        order_id=payment_data.order_id,
        user_id=current_user["id"],
        amount=order.total_amount,
        payment_method=payment_data.payment_method,
        payment_status=payment_status,
        transaction_id=transaction_id
    )

    db.add(new_payment)

    # Update order status
    if payment_status == "Success":
        order.status = "Processing"
    
    db.commit()
    db.refresh(new_payment)

    return new_payment


@router.get("/my-payments", response_model=List[PaymentResponse])
def get_my_payments(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    payments = db.query(Payment).filter(
        Payment.user_id == current_user["id"]
    ).all()

    if not payments:
        return []
    return payments


@router.get("/{payment_id}", response_model=PaymentResponse)
def get_payment(
    payment_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    payment = db.query(Payment).filter(
        Payment.id == payment_id,
        Payment.user_id == current_user["id"]
    ).first()

    if not payment:
        raise HTTPException(status_code=404, detail="Payment not found")
    return payment


@router.get("/order/{order_id}", response_model=PaymentResponse)
def get_payment_by_order(
    order_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    payment = db.query(Payment).filter(
        Payment.order_id == order_id,
        Payment.user_id == current_user["id"]
    ).first()

    if not payment:
        raise HTTPException(status_code=404, detail="No payment found for this order")
    return payment


@router.put("/{payment_id}/refund")
def refund_payment(
    payment_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    if current_user["role"] not in ["Admin", "Vendor"]:
        raise HTTPException(status_code=403, detail="Not authorized")

    payment = db.query(Payment).filter(Payment.id == payment_id).first()
    if not payment:
        raise HTTPException(status_code=404, detail="Payment not found")

    if payment.payment_status != "Success":
        raise HTTPException(status_code=400, detail="Only successful payments can be refunded")

    payment.payment_status = "Refunded"

    # Update order status
    order = db.query(Order).filter(Order.id == payment.order_id).first()
    if order:
        order.status = "Cancelled"

    db.commit()
    return {"message": "Payment refunded successfully"}