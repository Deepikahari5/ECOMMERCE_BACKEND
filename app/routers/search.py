from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import or_, and_, func
from typing import Optional, List

from app.database import get_db
from app.models.products import Product
from app.models.category import Category
from app.models.vendor import Vendor
from app.models.review import Review
from app.models.inventory import Inventory
from app.core.security import get_current_user
from app.core.rbac import (
    require_super_admin,
    require_vendor,
    require_customer,
    require_vendor_or_admin,
    require_roles
)
router = APIRouter(
    prefix="/search",
    tags=["Search & Filters"]
)


# ─── PRODUCT SEARCH ────────────────────────────────────────────

@router.get("/products")
def search_products(
    db: Session = Depends(get_db),
    keyword: Optional[str] = Query(None, description="Search by name or description"),
    category_id: Optional[int] = Query(None, description="Filter by category"),
    vendor_id: Optional[int] = Query(None, description="Filter by vendor"),
    min_price: Optional[float] = Query(None, description="Minimum price"),
    max_price: Optional[float] = Query(None, description="Maximum price"),
    in_stock: Optional[bool] = Query(None, description="Only show in stock items"),
    min_rating: Optional[float] = Query(None, description="Minimum average rating"),
    sort_by: Optional[str] = Query(
        "newest",
        description="Sort by: newest, price_asc, price_desc, rating, popular"
    ),
    page: int = Query(1, ge=1, description="Page number"),
    limit: int = Query(10, ge=1, le=100, description="Items per page")
):
    query = db.query(Product)

    # Keyword search
    if keyword:
        query = query.filter(
            or_(
                Product.name.ilike(f"%{keyword}%"),
                Product.description.ilike(f"%{keyword}%")
            )
        )

    # Category filter
    if category_id:
        query = query.filter(Product.category_id == category_id)

    # Vendor filter
    if vendor_id:
        query = query.filter(Product.vendor_id == vendor_id)

    # Price range filter
    if min_price is not None:
        query = query.filter(Product.price >= min_price)
    if max_price is not None:
        query = query.filter(Product.price <= max_price)

    # Stock filter
    if in_stock is True:
        query = query.filter(Product.stock > 0)

    # Get all products for rating filter
    products = query.all()

    # Rating filter
    if min_rating is not None:
        filtered = []
        for product in products:
            reviews = db.query(Review).filter(
                Review.product_id == product.id
            ).all()
            if reviews:
                avg = sum(r.rating for r in reviews) / len(reviews)
                if avg >= min_rating:
                    filtered.append(product)
        products = filtered
    
    # Sorting
    if sort_by == "price_asc":
        products.sort(key=lambda x: x.price)
    elif sort_by == "price_desc":
        products.sort(key=lambda x: x.price, reverse=True)
    elif sort_by == "newest":
        products.sort(key=lambda x: x.id, reverse=True)
    elif sort_by == "rating":
        def get_avg_rating(product):
            reviews = db.query(Review).filter(
                Review.product_id == product.id
            ).all()
            return sum(r.rating for r in reviews) / len(reviews) if reviews else 0
        products.sort(key=get_avg_rating, reverse=True)
    elif sort_by == "popular":
        from app.models.order import OrderItem
        def get_total_sold(product):
            from sqlalchemy import func
            total = db.query(
                func.sum(OrderItem.quantity)
            ).filter(
                OrderItem.product_id == product.id
            ).scalar() or 0
            return total
        products.sort(key=get_total_sold, reverse=True)

    # Pagination
    total = len(products)
    start = (page - 1) * limit
    end = start + limit
    paginated = products[start:end]

    # Build response
    result = []
    for product in paginated:
        reviews = db.query(Review).filter(
            Review.product_id == product.id
        ).all()

        avg_rating = (
            round(sum(r.rating for r in reviews) / len(reviews), 1)
            if reviews else 0.0
        )

        category = db.query(Category).filter(
            Category.id == product.category_id
        ).first()

        vendor = db.query(Vendor).filter(
            Vendor.id == product.vendor_id
        ).first()

        result.append({
            "id": product.id,
            "name": product.name,
            "description": product.description,
            "price": product.price,
            "stock": product.stock,
            "category": category.name if category else None,
            "vendor": vendor.business_name if vendor else None,
            "average_rating": avg_rating,
            "total_reviews": len(reviews)
        })

    return {
        "total": total,
        "page": page,
        "limit": limit,
        "total_pages": (total + limit - 1) // limit,
        "results": result
    }


# ─── CATEGORY SEARCH ───────────────────────────────────────────

@router.get("/categories")
def search_categories(
    db: Session = Depends(get_db),
    keyword: Optional[str] = Query(None, description="Search by category name")
):
    query = db.query(Category)

    if keyword:
        query = query.filter(
            Category.name.ilike(f"%{keyword}%")
        )

    categories = query.all()

    result = []
    for category in categories:
        total_products = db.query(Product).filter(
            Product.category_id == category.id
        ).count()

        result.append({
            "id": category.id,
            "name": category.name,
            "description": category.description,
            "total_products": total_products
        })

    return result


# ─── VENDOR SEARCH ─────────────────────────────────────────────

@router.get("/vendors")
def search_vendors(
    db: Session = Depends(get_db),
    keyword: Optional[str] = Query(None, description="Search by business name")
):
    query = db.query(Vendor)

    if keyword:
        query = query.filter(
            Vendor.business_name.ilike(f"%{keyword}%")
        )

    vendors = query.all()

    result = []
    for vendor in vendors:
        total_products = db.query(Product).filter(
            Product.vendor_id == vendor.id
        ).count()

        product_ids = [
            p.id for p in db.query(Product).filter(
                Product.vendor_id == vendor.id
            ).all()
        ]

        avg_rating = 0.0
        if product_ids:
            reviews = db.query(Review).filter(
                Review.product_id.in_(product_ids)
            ).all()
            if reviews:
                avg_rating = round(
                    sum(r.rating for r in reviews) / len(reviews), 1
                )

        result.append({
            "id": vendor.id,
            "business_name": vendor.business_name,
            "address": vendor.address,
            "contact_number": vendor.contact_number,
            "total_products": total_products,
            "average_rating": avg_rating
        })

    return result


# ─── ADVANCED FILTER ───────────────────────────────────────────

@router.get("/filters")
def get_filter_options(db: Session = Depends(get_db)):
    # Get all categories
    categories = db.query(Category).all()

    # Get price range
    min_price = db.query(func.min(Product.price)).scalar() or 0
    max_price = db.query(func.max(Product.price)).scalar() or 0

    # Get all vendors
    vendors = db.query(Vendor).all()

    return {
        "categories": [
            {"id": c.id, "name": c.name}
            for c in categories
        ],
        "price_range": {
            "min": min_price,
            "max": max_price
        },
        "vendors": [
            {"id": v.id, "name": v.business_name}
            for v in vendors
        ],
        "sort_options": [
            "newest",
            "price_asc",
            "price_desc",
            "rating",
            "popular"
        ],
        "rating_options": [1, 2, 3, 4, 5]
    }