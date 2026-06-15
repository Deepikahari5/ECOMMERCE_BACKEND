from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List

from app.database import get_db
from app.models.role import Role, UserRole
from app.models.user import User
from app.schemas.role import (
    RoleCreate,
    RoleUpdate,
    RoleResponse,
    AssignRoleRequest,
    UserRoleResponse
)
from app.core.rbac import require_super_admin
from app.core.rbac import (
    require_super_admin,
    require_vendor,
    require_customer,
    require_vendor_or_admin,
    require_roles
)
router = APIRouter(
    prefix="/roles",
    tags=["Roles & RBAC"]
)


@router.post("/", response_model=RoleResponse)
def create_role(
    role_data: RoleCreate,
    db: Session = Depends(get_db),
    current_user=Depends(require_super_admin)
):
    existing = db.query(Role).filter(Role.name == role_data.name).first()
    if existing:
        raise HTTPException(status_code=400, detail="Role already exists")

    new_role = Role(
        name=role_data.name,
        description=role_data.description
    )
    db.add(new_role)
    db.commit()
    db.refresh(new_role)
    return new_role


@router.get("/", response_model=List[RoleResponse])
def get_all_roles(
    db: Session = Depends(get_db),
    current_user=Depends(require_super_admin)
):
    return db.query(Role).all()


@router.get("/{role_id}", response_model=RoleResponse)
def get_role(
    role_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_super_admin)
):
    role = db.query(Role).filter(Role.id == role_id).first()
    if not role:
        raise HTTPException(status_code=404, detail="Role not found")
    return role


@router.put("/{role_id}", response_model=RoleResponse)
def update_role(
    role_id: int,
    role_data: RoleUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(require_super_admin)
):
    role = db.query(Role).filter(Role.id == role_id).first()
    if not role:
        raise HTTPException(status_code=404, detail="Role not found")

    if role_data.name is not None:
        role.name = role_data.name
    if role_data.description is not None:
        role.description = role_data.description

    db.commit()
    db.refresh(role)
    return role


@router.delete("/{role_id}")
def delete_role(
    role_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_super_admin)
):
    role = db.query(Role).filter(Role.id == role_id).first()
    if not role:
        raise HTTPException(status_code=404, detail="Role not found")

    db.delete(role)
    db.commit()
    return {"message": "Role deleted successfully"}


@router.post("/assign", response_model=UserRoleResponse)
def assign_role(
    data: AssignRoleRequest,
    db: Session = Depends(get_db),
    current_user=Depends(require_super_admin)
):
    # Check user exists
    user = db.query(User).filter(User.id == data.user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    # Check role exists
    role = db.query(Role).filter(Role.id == data.role_id).first()
    if not role:
        raise HTTPException(status_code=404, detail="Role not found")

    # Check already assigned
    existing = db.query(UserRole).filter(
        UserRole.user_id == data.user_id,
        UserRole.role_id == data.role_id
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="Role already assigned to user")

    user_role = UserRole(
        user_id=data.user_id,
        role_id=data.role_id
    )
    db.add(user_role)

    # Update user role column
    user.role = role.name
    db.commit()
    db.refresh(user_role)
    return user_role


@router.delete("/revoke/{user_id}/{role_id}")
def revoke_role(
    user_id: int,
    role_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_super_admin)
):
    user_role = db.query(UserRole).filter(
        UserRole.user_id == user_id,
        UserRole.role_id == role_id
    ).first()

    if not user_role:
        raise HTTPException(status_code=404, detail="Role not assigned to user")

    db.delete(user_role)
    db.commit()
    return {"message": "Role revoked successfully"}


@router.get("/user/{user_id}")
def get_user_roles(
    user_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_super_admin)
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    user_roles = db.query(UserRole).filter(
        UserRole.user_id == user_id
    ).all()

    result = []
    for ur in user_roles:
        role = db.query(Role).filter(Role.id == ur.role_id).first()
        result.append({
            "user_id": ur.user_id,
            "role_id": ur.role_id,
            "role_name": role.name,
            "assigned_at": ur.created_at
        })

    return {
        "user_id": user_id,
        "full_name": user.full_name,
        "email": user.email,
        "roles": result
    }