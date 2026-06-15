from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List

from app.database import get_db
from app.models.inventory import Inventory
from app.models.products import Product
from app.models.vendor import Vendor
from app.schemas.inventory import InventoryCreate, InventoryUpdate, InventoryResponse
from app.core.security import get_current_user
from app.core.rbac import (
    require_super_admin,
    require_vendor,
    require_customer,
    require_vendor_or_admin,
    require_roles
)
router = APIRouter(
    prefix="/inventory",
    tags=["Inventory"]
)


@router.post("/", response_model=InventoryResponse)
def create_inventory(
    inventory_data: InventoryCreate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    if current_user["role"] not in ["Vendor", "Admin"]:
        raise HTTPException(status_code=403, detail="Not authorized")

    # Check product exists
    product = db.query(Product).filter(Product.id == inventory_data.product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    # Check vendor owns product
    if current_user["role"] == "Vendor":
        vendor = db.query(Vendor).filter(Vendor.user_id == current_user["id"]).first()
        if product.vendor_id != vendor.id:
            raise HTTPException(status_code=403, detail="This product does not belong to you")

    # Check inventory already exists
    existing = db.query(Inventory).filter(
        Inventory.product_id == inventory_data.product_id
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="Inventory already exists for this product")

    new_inventory = Inventory(
        product_id=inventory_data.product_id,
        quantity=inventory_data.quantity,
        low_stock_threshold=inventory_data.low_stock_threshold
    )

    # Sync product stock
    product.stock = inventory_data.quantity

    db.add(new_inventory)
    db.commit()
    db.refresh(new_inventory)

    new_inventory.is_low_stock = new_inventory.quantity <= new_inventory.low_stock_threshold
    return new_inventory


@router.get("/", response_model=List[InventoryResponse])
def get_all_inventory(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    if current_user["role"] not in ["Vendor", "Admin"]:
        raise HTTPException(status_code=403, detail="Not authorized")

    if current_user["role"] == "Admin":
        inventory_list = db.query(Inventory).all()
    else:
        vendor = db.query(Vendor).filter(Vendor.user_id == current_user["id"]).first()
        vendor_products = db.query(Product).filter(Product.vendor_id == vendor.id).all()
        product_ids = [p.id for p in vendor_products]
        inventory_list = db.query(Inventory).filter(
            Inventory.product_id.in_(product_ids)
        ).all()

    for item in inventory_list:
        item.is_low_stock = item.quantity <= item.low_stock_threshold

    return inventory_list


@router.get("/low-stock", response_model=List[InventoryResponse])
def get_low_stock(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    if current_user["role"] not in ["Vendor", "Admin"]:
        raise HTTPException(status_code=403, detail="Not authorized")

    if current_user["role"] == "Admin":
        inventory_list = db.query(Inventory).all()
    else:
        vendor = db.query(Vendor).filter(Vendor.user_id == current_user["id"]).first()
        vendor_products = db.query(Product).filter(Product.vendor_id == vendor.id).all()
        product_ids = [p.id for p in vendor_products]
        inventory_list = db.query(Inventory).filter(
            Inventory.product_id.in_(product_ids)
        ).all()

    low_stock = [
        item for item in inventory_list
        if item.quantity <= item.low_stock_threshold
    ]

    for item in low_stock:
        item.is_low_stock = True

    return low_stock


@router.get("/{product_id}", response_model=InventoryResponse)
def get_inventory_by_product(
    product_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    if current_user["role"] not in ["Vendor", "Admin"]:
        raise HTTPException(status_code=403, detail="Not authorized")

    inventory = db.query(Inventory).filter(
        Inventory.product_id == product_id
    ).first()

    if not inventory:
        raise HTTPException(status_code=404, detail="Inventory not found for this product")

    inventory.is_low_stock = inventory.quantity <= inventory.low_stock_threshold
    return inventory


@router.put("/{product_id}", response_model=InventoryResponse)
def update_inventory(
    product_id: int,
    inventory_data: InventoryUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    if current_user["role"] not in ["Vendor", "Admin"]:
        raise HTTPException(status_code=403, detail="Not authorized")

    inventory = db.query(Inventory).filter(
        Inventory.product_id == product_id
    ).first()

    if not inventory:
        raise HTTPException(status_code=404, detail="Inventory not found")

    if current_user["role"] == "Vendor":
        vendor = db.query(Vendor).filter(Vendor.user_id == current_user["id"]).first()
        product = db.query(Product).filter(Product.id == product_id).first()
        if product.vendor_id != vendor.id:
            raise HTTPException(status_code=403, detail="This product does not belong to you")

    if inventory_data.quantity is not None:
        inventory.quantity = inventory_data.quantity
        # Sync product stock
        product = db.query(Product).filter(Product.id == product_id).first()
        product.stock = inventory_data.quantity

    if inventory_data.low_stock_threshold is not None:
        inventory.low_stock_threshold = inventory_data.low_stock_threshold

    db.commit()
    db.refresh(inventory)

    inventory.is_low_stock = inventory.quantity <= inventory.low_stock_threshold
    return inventory


@router.put("/{product_id}/restock", response_model=InventoryResponse)
def restock_inventory(
    product_id: int,
    quantity: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    if current_user["role"] not in ["Vendor", "Admin"]:
        raise HTTPException(status_code=403, detail="Not authorized")

    inventory = db.query(Inventory).filter(
        Inventory.product_id == product_id
    ).first()

    if not inventory:
        raise HTTPException(status_code=404, detail="Inventory not found")

    if current_user["role"] == "Vendor":
        vendor = db.query(Vendor).filter(Vendor.user_id == current_user["id"]).first()
        product = db.query(Product).filter(Product.id == product_id).first()
        if product.vendor_id != vendor.id:
            raise HTTPException(status_code=403, detail="This product does not belong to you")

    # Add to existing quantity
    inventory.quantity += quantity

    # Sync product stock
    product = db.query(Product).filter(Product.id == product_id).first()
    product.stock = inventory.quantity

    db.commit()
    db.refresh(inventory)

    inventory.is_low_stock = inventory.quantity <= inventory.low_stock_threshold
    return inventory


@router.delete("/{product_id}")
def delete_inventory(
    product_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    if current_user["role"] != "Admin":
        raise HTTPException(status_code=403, detail="Only Admin can delete inventory")

    inventory = db.query(Inventory).filter(
        Inventory.product_id == product_id
    ).first()

    if not inventory:
        raise HTTPException(status_code=404, detail="Inventory not found")

    db.delete(inventory)
    db.commit()
    return {"message": "Inventory deleted successfully"}