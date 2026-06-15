from pydantic import BaseModel, EmailStr, model_validator
from typing import Optional

class UserCreate(BaseModel):
    full_name: str
    email: EmailStr
    password: str
    role: str
    business_name: Optional[str] = None
    gst_number: Optional[str] = None
    contact_number: Optional[str] = None
    address: Optional[str] = None

    @model_validator(mode="after")
    def check_vendor_fields(self):
        if self.role == "Vendor":
            missing = []
            if not self.business_name:
                missing.append("business_name")
            if not self.gst_number:
                missing.append("gst_number")
            if not self.contact_number:
                missing.append("contact_number")
            if not self.address:
                missing.append("address")
            if missing:
                raise ValueError(f"Required for Vendor role: {', '.join(missing)}")
        return self


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class UserResponse(BaseModel):
    id: int
    full_name: str
    email: str
    role: str

    class Config:
        from_attributes = True


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str
    confirm_password: str


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str
    confirm_password: str


class RefreshTokenRequest(BaseModel):
    refresh_token: str