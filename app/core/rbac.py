from fastapi import Depends, HTTPException
from app.core.security import get_current_user

def require_roles(*roles):
    def role_checker(current_user=Depends(get_current_user)):
        if current_user["role"] not in roles:
            raise HTTPException(
                status_code=403,
                detail=f"Access denied. Required roles: {list(roles)}"
            )
        return current_user
    return role_checker

# Pre-built role dependencies
def require_super_admin(current_user=Depends(get_current_user)):
    if current_user["role"] != "SuperAdmin":
        raise HTTPException(
            status_code=403,
            detail="SuperAdmin access required"
        )
    return current_user

def require_vendor(current_user=Depends(get_current_user)):
    if current_user["role"] != "Vendor":
        raise HTTPException(
            status_code=403,
            detail="Vendor access required"
        )
    return current_user

def require_customer(current_user=Depends(get_current_user)):
    if current_user["role"] != "Customer":
        raise HTTPException(
            status_code=403,
            detail="Customer access required"
        )
    return current_user

def require_vendor_or_admin(current_user=Depends(get_current_user)):
    if current_user["role"] not in ["Vendor", "SuperAdmin"]:
        raise HTTPException(
            status_code=403,
            detail="Vendor or SuperAdmin access required"
        )
    return current_user