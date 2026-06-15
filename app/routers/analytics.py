from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import List
from datetime import datetime, timedelta

from app.database import get_db
from app.models.order import Order, OrderItem
from app.models.products import Product
from app.models.user import User
from app.models.vendor import Vendor
from app.models.payments import Payment
from app.models.review import Review
from app.models.cart import Cart
from app.core.security import get_current_user
from app.core.rbac import (
    require_super_admin,
    require_vendor,
    require_customer,
    require_vendor_or_admin,
    require_roles
)
router = APIRouter(
    prefix="/analytics",
    tags=["Reports & Analytics"]
)


# ─── ADMIN ANALYTICS ───────────────────────────────────────────

@router.get("/admin/dashboard")
def admin_dashboard(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    if current_user["role"] != "Admin":
        raise HTTPException(status_code=403, detail="Admin only")

    total_users = db.query(User).count()
    total_vendors = db.query(Vendor).count()
    total_products = db.query(Product).count()
    total_orders = db.query(Order).count()

    total_revenue = db.query(
        func.sum(Payment.amount)
    ).filter(
        Payment.payment_status == "Success"
    ).scalar() or 0

    pending_orders = db.query(Order).filter(
        Order.status == "Pending"
    ).count()

    delivered_orders = db.query(Order).filter(
        Order.status == "Delivered"
    ).count()

    cancelled_orders = db.query(Order).filter(
        Order.status == "Cancelled"
    ).count()

    return {
        "total_users": total_users,
        "total_vendors": total_vendors,
        "total_products": total_products,
        "total_orders": total_orders,
        "total_revenue": round(total_revenue, 2),
        "order_summary": {
            "pending": pending_orders,
            "delivered": delivered_orders,
            "cancelled": cancelled_orders
        }
    }


@router.get("/admin/revenue")
def admin_revenue(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    if current_user["role"] != "Admin":
        raise HTTPException(status_code=403, detail="Admin only")

    # Revenue by payment method
    payment_methods = ["Card", "UPI", "NetBanking", "COD"]
    revenue_by_method = {}

    for method in payment_methods:
        total = db.query(
            func.sum(Payment.amount)
        ).filter(
            Payment.payment_method == method,
            Payment.payment_status == "Success"
        ).scalar() or 0
        revenue_by_method[method] = round(total, 2)

    # Daily revenue last 7 days
    daily_revenue = []
    for i in range(7):
        date = datetime.utcnow() - timedelta(days=i)
        start = date.replace(hour=0, minute=0, second=0)
        end = date.replace(hour=23, minute=59, second=59)

        total = db.query(
            func.sum(Payment.amount)
        ).filter(
            Payment.payment_status == "Success",
            Payment.created_at >= start,
            Payment.created_at <= end
        ).scalar() or 0

        daily_revenue.append({
            "date": date.strftime("%Y-%m-%d"),
            "revenue": round(total, 2)
        })

    return {
        "revenue_by_payment_method": revenue_by_method,
        "daily_revenue_last_7_days": daily_revenue
    }


@router.get("/admin/top-products")
def admin_top_products(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    if current_user["role"] != "Admin":
        raise HTTPException(status_code=403, detail="Admin only")

    # Top 10 best selling products
    top_products = db.query(
        Product.id,
        Product.name,
        Product.price,
        func.sum(OrderItem.quantity).label("total_sold"),
        func.sum(OrderItem.quantity * OrderItem.price).label("total_revenue")
    ).join(
        OrderItem, OrderItem.product_id == Product.id
    ).group_by(
        Product.id, Product.name, Product.price
    ).order_by(
        func.sum(OrderItem.quantity).desc()
    ).limit(10).all()

    return [
        {
            "product_id": p.id,
            "product_name": p.name,
            "price": p.price,
            "total_sold": p.total_sold,
            "total_revenue": round(p.total_revenue, 2)
        }
        for p in top_products
    ]


@router.get("/admin/top-vendors")
def admin_top_vendors(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    if current_user["role"] != "Admin":
        raise HTTPException(status_code=403, detail="Admin only")

    vendors = db.query(Vendor).all()
    result = []

    for vendor in vendors:
        products = db.query(Product).filter(
            Product.vendor_id == vendor.id
        ).all()

        product_ids = [p.id for p in products]

        total_sold = db.query(
            func.sum(OrderItem.quantity)
        ).filter(
            OrderItem.product_id.in_(product_ids)
        ).scalar() or 0

        total_revenue = db.query(
            func.sum(OrderItem.quantity * OrderItem.price)
        ).filter(
            OrderItem.product_id.in_(product_ids)
        ).scalar() or 0

        result.append({
            "vendor_id": vendor.id,
            "business_name": vendor.business_name,
            "total_products": len(products),
            "total_sold": total_sold,
            "total_revenue": round(total_revenue, 2)
        })

    result.sort(key=lambda x: x["total_revenue"], reverse=True)
    return result


@router.get("/admin/users")
def admin_user_report(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    if current_user["role"] != "Admin":
        raise HTTPException(status_code=403, detail="Admin only")

    users = db.query(User).all()
    result = []

    for user in users:
        total_orders = db.query(Order).filter(
            Order.user_id == user.id
        ).count()

        total_spent = db.query(
            func.sum(Payment.amount)
        ).filter(
            Payment.user_id == user.id,
            Payment.payment_status == "Success"
        ).scalar() or 0

        result.append({
            "user_id": user.id,
            "full_name": user.full_name,
            "email": user.email,
            "role": user.role,
            "total_orders": total_orders,
            "total_spent": round(total_spent, 2)
        })

    return result


# ─── VENDOR ANALYTICS ──────────────────────────────────────────

@router.get("/vendor/dashboard")
def vendor_dashboard(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    if current_user["role"] != "Vendor":
        raise HTTPException(status_code=403, detail="Vendor only")

    vendor = db.query(Vendor).filter(
        Vendor.user_id == current_user["id"]
    ).first()

    if not vendor:
        raise HTTPException(status_code=404, detail="Vendor profile not found")

    products = db.query(Product).filter(
        Product.vendor_id == vendor.id
    ).all()

    product_ids = [p.id for p in products]

    total_products = len(products)

    total_sold = db.query(
        func.sum(OrderItem.quantity)
    ).filter(
        OrderItem.product_id.in_(product_ids)
    ).scalar() or 0

    total_revenue = db.query(
        func.sum(OrderItem.quantity * OrderItem.price)
    ).filter(
        OrderItem.product_id.in_(product_ids)
    ).scalar() or 0

    total_orders = db.query(
        func.count(OrderItem.order_id.distinct())
    ).filter(
        OrderItem.product_id.in_(product_ids)
    ).scalar() or 0

    total_reviews = db.query(Review).filter(
        Review.product_id.in_(product_ids)
    ).count()

    avg_rating = db.query(
        func.avg(Review.rating)
    ).filter(
        Review.product_id.in_(product_ids)
    ).scalar() or 0

    return {
        "business_name": vendor.business_name,
        "total_products": total_products,
        "total_orders": total_orders,
        "total_sold": total_sold,
        "total_revenue": round(total_revenue, 2),
        "total_reviews": total_reviews,
        "average_rating": round(avg_rating, 1)
    }


@router.get("/vendor/top-products")
def vendor_top_products(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    if current_user["role"] != "Vendor":
        raise HTTPException(status_code=403, detail="Vendor only")

    vendor = db.query(Vendor).filter(
        Vendor.user_id == current_user["id"]
    ).first()

    top_products = db.query(
        Product.id,
        Product.name,
        Product.price,
        func.sum(OrderItem.quantity).label("total_sold"),
        func.sum(OrderItem.quantity * OrderItem.price).label("total_revenue")
    ).join(
        OrderItem, OrderItem.product_id == Product.id
    ).filter(
        Product.vendor_id == vendor.id
    ).group_by(
        Product.id, Product.name, Product.price
    ).order_by(
        func.sum(OrderItem.quantity).desc()
    ).limit(5).all()

    return [
        {
            "product_id": p.id,
            "product_name": p.name,
            "price": p.price,
            "total_sold": p.total_sold,
            "total_revenue": round(p.total_revenue, 2)
        }
        for p in top_products
    ]


@router.get("/vendor/sales")
def vendor_sales_report(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    if current_user["role"] != "Vendor":
        raise HTTPException(status_code=403, detail="Vendor only")

    vendor = db.query(Vendor).filter(
        Vendor.user_id == current_user["id"]
    ).first()

    products = db.query(Product).filter(
        Product.vendor_id == vendor.id
    ).all()

    product_ids = [p.id for p in products]

    # Daily sales last 7 days
    daily_sales = []
    for i in range(7):
        date = datetime.utcnow() - timedelta(days=i)
        start = date.replace(hour=0, minute=0, second=0)
        end = date.replace(hour=23, minute=59, second=59)

        orders_on_day = db.query(Order).filter(
            Order.created_at >= start,
            Order.created_at <= end
        ).all()

        order_ids = [o.id for o in orders_on_day]

        revenue = db.query(
            func.sum(OrderItem.quantity * OrderItem.price)
        ).filter(
            OrderItem.order_id.in_(order_ids),
            OrderItem.product_id.in_(product_ids)
        ).scalar() or 0

        daily_sales.append({
            "date": date.strftime("%Y-%m-%d"),
            "revenue": round(revenue, 2)
        })

    return {
        "vendor": vendor.business_name,
        "daily_sales_last_7_days": daily_sales
    }


# ─── CUSTOMER ANALYTICS ────────────────────────────────────────

@router.get("/customer/summary")
def customer_summary(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    total_orders = db.query(Order).filter(
        Order.user_id == current_user["id"]
    ).count()

    total_spent = db.query(
        func.sum(Payment.amount)
    ).filter(
        Payment.user_id == current_user["id"],
        Payment.payment_status == "Success"
    ).scalar() or 0

    pending_orders = db.query(Order).filter(
        Order.user_id == current_user["id"],
        Order.status == "Pending"
    ).count()

    delivered_orders = db.query(Order).filter(
        Order.user_id == current_user["id"],
        Order.status == "Delivered"
    ).count()

    total_reviews = db.query(Review).filter(
        Review.user_id == current_user["id"]
    ).count()

    cart_items = db.query(Cart).filter(
        Cart.user_id == current_user["id"]
    ).count()

    return {
        "total_orders": total_orders,
        "total_spent": round(total_spent, 2),
        "order_summary": {
            "pending": pending_orders,
            "delivered": delivered_orders
        },
        "total_reviews": total_reviews,
        "cart_items": cart_items
    }