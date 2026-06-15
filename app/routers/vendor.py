from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.vendor import Vendor
from app.models.user import User
from app.schemas.vendor import VendorCreate
from app.core.security import get_current_user 
from app.models.vendor import Vendor
from app.models.user import User
from app.schemas.vendor import VendorCreate
from app.core.security import get_current_user 
from app.core.rbac import (
    require_super_admin,
    require_vendor,
    require_customer,
    require_vendor_or_admin,
    require_roles
)
router = APIRouter(
    prefix="/vendors",
    tags=["Vendors"]
)

# Create Vendor
@router.post("/vendors/")
def create_vendor(
    vendor: VendorCreate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    existing_vendor = db.query(Vendor).filter(
        Vendor.user_id == current_user["id"]
    ).first()

   
    if existing_vendor:
        existing_vendor.business_name = vendor.business_name
        existing_vendor.gst_number = vendor.gst_number
        existing_vendor.contact_number = vendor.contact_number
        existing_vendor.address = vendor.address
        db.commit()
        db.refresh(existing_vendor)
        return {"message": "Vendor profile updated successfully", "vendor": existing_vendor}

    # Create new vendor if doesn't exist
    new_vendor = Vendor(
        user_id=current_user["id"],
        business_name=vendor.business_name,
        gst_number=vendor.gst_number,
        contact_number=vendor.contact_number,
        address=vendor.address
    )

    db.add(new_vendor)
    db.commit()
    db.refresh(new_vendor)

    return {"message": "Vendor profile created successfully", "vendor": new_vendor}

# Get All Vendors
@router.get("/")
def get_all_vendors(
    db: Session = Depends(get_db)
):
    return db.query(Vendor).all()


# Get Vendor By ID
@router.get("/{vendor_id}")
def get_vendor(
    vendor_id: int,
    db: Session = Depends(get_db)
):
    vendor = db.query(Vendor).filter(
        Vendor.id == vendor_id
    ).first()

    if vendor is None:
        raise HTTPException(
            status_code=404,
            detail="Vendor not found"
        )

    return vendor


# Get My Vendor Profile
@router.get("/me/profile")
def get_my_vendor_profile(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    vendor = db.query(Vendor).filter(
        Vendor.user_id == current_user["id"]
    ).first()

    if vendor is None:
        raise HTTPException(
            status_code=404,
            detail="Vendor profile not found"
        )

    return vendor


# Update Vendor
@router.put("/{vendor_id}")
def update_vendor(
    vendor_id: int,
    vendor: VendorCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    existing_vendor = db.query(Vendor).filter(
        Vendor.id == vendor_id,
        Vendor.user_id == current_user["id"]
    ).first()

    if existing_vendor is None:
        raise HTTPException(
            status_code=404,
            detail="Vendor not found"
        )

    existing_vendor.business_name = vendor.business_name
    existing_vendor.gst_number = vendor.gst_number
    existing_vendor.contact_number = vendor.contact_number
    existing_vendor.address = vendor.address

    db.commit()
    db.refresh(existing_vendor)

    return {
        "message": "Vendor Updated Successfully"
    }


# Delete Vendor
@router.delete("/{vendor_id}")
def delete_vendor(
    vendor_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    vendor = db.query(Vendor).filter(
        Vendor.id == vendor_id,
        Vendor.user_id == current_user["id"]
    ).first()

    if vendor is None:
        raise HTTPException(
            status_code=404,
            detail="Vendor not found"
        )

    db.delete(vendor)
    db.commit()

    return {
        "message": "Vendor Deleted Successfully"
    }