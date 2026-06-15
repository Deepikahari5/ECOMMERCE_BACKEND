from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List

from app.database import get_db
from app.models.products import Product
from app.models.vendor import Vendor
from app.schemas.products import ProductCreate, ProductUpdate, ProductResponse
from app.core.rbac import require_vendor, require_super_admin
from app.core.security import get_current_user

router = APIRouter(
    prefix="/products",
    tags=["Products"]
)


@router.post("/", response_model=ProductResponse)
def create_product(
    product_data: ProductCreate,
    db: Session = Depends(get_db),
    current_user=Depends(require_vendor)      # 👈 Vendor only
):
    vendor = db.query(Vendor).filter(Vendor.user_id == current_user["id"]).first()
    if not vendor:
        raise HTTPException(status_code=404, detail="Vendor profile not found")

    new_product = Product(
        name=product_data.name,
        description=product_data.description,
        price=product_data.price,
        stock=product_data.stock,
        category_id=product_data.category_id,
        vendor_id=vendor.id
    )
    db.add(new_product)
    db.commit()
    db.refresh(new_product)
    return new_product


@router.get("/", response_model=List[ProductResponse])
def get_all_products(db: Session = Depends(get_db)):  # 👈 Public, no role needed
    return db.query(Product).all()


@router.get("/{product_id}", response_model=ProductResponse)
def get_product(
    product_id: int,
    db: Session = Depends(get_db)             # 👈 Public
):
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    return product


@router.put("/{product_id}", response_model=ProductResponse)
def update_product(
    product_id: int,
    product_data: ProductUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(require_vendor)      # 👈 Vendor only
):
    vendor = db.query(Vendor).filter(Vendor.user_id == current_user["id"]).first()
    if not vendor:
        raise HTTPException(status_code=404, detail="Vendor profile not found")

    product = db.query(Product).filter(
        Product.id == product_id,
        Product.vendor_id == vendor.id
    ).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found or not yours")

    if product_data.name is not None:
        product.name = product_data.name
    if product_data.description is not None:
        product.description = product_data.description
    if product_data.price is not None:
        product.price = product_data.price
    if product_data.stock is not None:
        product.stock = product_data.stock
    if product_data.category_id is not None:
        product.category_id = product_data.category_id

    db.commit()
    db.refresh(product)
    return product


@router.delete("/{product_id}")
def delete_product(
    product_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_vendor)      # 👈 Vendor only
):
    vendor = db.query(Vendor).filter(Vendor.user_id == current_user["id"]).first()
    if not vendor:
        raise HTTPException(status_code=404, detail="Vendor profile not found")

    product = db.query(Product).filter(
        Product.id == product_id,
        Product.vendor_id == vendor.id
    ).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found or not yours")

    db.delete(product)
    db.commit()
    return {"message": "Product deleted successfully"}