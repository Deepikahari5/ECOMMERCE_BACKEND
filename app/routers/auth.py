from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session
from fastapi.security import OAuth2PasswordRequestForm
from datetime import datetime, timedelta
import secrets

from app.database import get_db
from app.models.user import User
from app.models.password_reset import PasswordResetToken
from app.schemas.user import (
    UserCreate,
    UserResponse,
    ChangePasswordRequest,
    ForgotPasswordRequest,
    ResetPasswordRequest,
    RefreshTokenRequest
)
from app.core.security import (
    hash_password,
    verify_password,
    create_access_token,
    create_refresh_token,
    verify_refresh_token,
    get_current_user
)
from app.core.audit import log_action
from app.core.rbac import (
    require_super_admin,
    require_vendor,
    require_customer,
    require_vendor_or_admin,
    require_roles
)
router = APIRouter(
    prefix="/auth",
    tags=["Authentication"]
)


@router.post("/register")
def register(
    request: Request,
    user: UserCreate,
    db: Session = Depends(get_db)
):
    existing_user = db.query(User).filter(User.email == user.email).first()

    if existing_user:
        log_action(
            db=db,
            action="REGISTER",
            module="Auth",
            description=f"Failed registration for {user.email} - already exists",
            ip_address=request.client.host,
            status="Failed"
        )
        raise HTTPException(status_code=400, detail="Email already registered")

    new_user = User(
        full_name=user.full_name,
        email=user.email,
        password=hash_password(user.password),
        role=user.role,
        business_name=user.business_name,
        gst_number=user.gst_number,
        contact_number=user.contact_number,
        address=user.address
    )

    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    log_action(
        db=db,
        action="REGISTER",
        module="Auth",
        description=f"New user registered: {user.email} as {user.role}",
        user_id=new_user.id,
        ip_address=request.client.host,
        status="Success"
    )

    return {"message": "User registered successfully"}


@router.post("/login")
def login(
    request: Request,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(User.email == form_data.username).first()

    if not user:
        log_action(
            db=db,
            action="LOGIN",
            module="Auth",
            description=f"Failed login for {form_data.username} - not found",
            ip_address=request.client.host,
            status="Failed"
        )
        raise HTTPException(status_code=401, detail="Invalid Email")

    if not verify_password(form_data.password, user.password):
        log_action(
            db=db,
            action="LOGIN",
            module="Auth",
            description=f"Failed login for {form_data.username} - wrong password",
            user_id=user.id,
            ip_address=request.client.host,
            status="Failed"
        )
        raise HTTPException(status_code=401, detail="Invalid Password")

    access_token = create_access_token({
        "id": user.id,
        "sub": user.email,
        "role": user.role
    })

    refresh_token = create_refresh_token({
        "id": user.id,
        "sub": user.email,
        "role": user.role
    })

    log_action(
        db=db,
        action="LOGIN",
        module="Auth",
        description=f"User logged in: {user.email}",
        user_id=user.id,
        ip_address=request.client.host,
        status="Success"
    )

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer"
    }


@router.post("/refresh-token")
def refresh_token(
    token_data: RefreshTokenRequest,
    db: Session = Depends(get_db)
):
    payload = verify_refresh_token(token_data.refresh_token)

    user = db.query(User).filter(User.id == payload["id"]).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    new_access_token = create_access_token({
        "id": user.id,
        "sub": user.email,
        "role": user.role
    })

    new_refresh_token = create_refresh_token({
        "id": user.id,
        "sub": user.email,
        "role": user.role
    })

    return {
        "access_token": new_access_token,
        "refresh_token": new_refresh_token,
        "token_type": "bearer"
    }


@router.post("/change-password")
def change_password(
    request: Request,
    password_data: ChangePasswordRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    if password_data.new_password != password_data.confirm_password:
        raise HTTPException(status_code=400, detail="Passwords do not match")

    user = db.query(User).filter(User.id == current_user["id"]).first()

    if not verify_password(password_data.current_password, user.password):
        raise HTTPException(status_code=400, detail="Current password is incorrect")

    user.password = hash_password(password_data.new_password)
    db.commit()

    log_action(
        db=db,
        action="CHANGE_PASSWORD",
        module="Auth",
        description=f"User changed password: {user.email}",
        user_id=user.id,
        ip_address=request.client.host,
        status="Success"
    )

    return {"message": "Password changed successfully"}


@router.post("/forgot-password")
def forgot_password(
    request: Request,
    data: ForgotPasswordRequest,
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(User.email == data.email).first()

    if not user:
        # Don't reveal if email exists or not
        return {"message": "If this email exists, a reset link has been sent"}

    # Generate reset token
    token = secrets.token_urlsafe(32)
    expires_at = datetime.utcnow() + timedelta(hours=1)

    # Invalidate old tokens
    db.query(PasswordResetToken).filter(
        PasswordResetToken.user_id == user.id,
        PasswordResetToken.is_used == False
    ).update({"is_used": True})

    reset_token = PasswordResetToken(
        user_id=user.id,
        token=token,
        expires_at=expires_at
    )

    db.add(reset_token)
    db.commit()

    log_action(
        db=db,
        action="FORGOT_PASSWORD",
        module="Auth",
        description=f"Password reset requested for: {user.email}",
        user_id=user.id,
        ip_address=request.client.host,
        status="Success"
    )

    # In production send this token via email
    # For now return it directly for testing
    return {
        "message": "Password reset token generated",
        "reset_token": token,
        "expires_at": expires_at,
        "note": "In production this token will be sent via email"
    }


@router.post("/reset-password")
def reset_password(
    request: Request,
    data: ResetPasswordRequest,
    db: Session = Depends(get_db)
):
    if data.new_password != data.confirm_password:
        raise HTTPException(status_code=400, detail="Passwords do not match")

    # Find valid token
    reset_token = db.query(PasswordResetToken).filter(
        PasswordResetToken.token == data.token,
        PasswordResetToken.is_used == False,
        PasswordResetToken.expires_at >= datetime.utcnow()
    ).first()

    if not reset_token:
        raise HTTPException(
            status_code=400,
            detail="Invalid or expired reset token"
        )

    # Update password
    user = db.query(User).filter(User.id == reset_token.user_id).first()
    user.password = hash_password(data.new_password)

    # Mark token as used
    reset_token.is_used = True
    db.commit()

    log_action(
        db=db,
        action="RESET_PASSWORD",
        module="Auth",
        description=f"Password reset successful for: {user.email}",
        user_id=user.id,
        ip_address=request.client.host,
        status="Success"
    )

    return {"message": "Password reset successfully"}


@router.get("/profile", response_model=UserResponse)
def profile(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    user = db.query(User).filter(User.id == current_user["id"]).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user