from pydantic import BaseModel


class VendorCreate(BaseModel):
    user_id: int
    business_name: str
    gst_number: str
    contact_number: str
    address: str


class VendorUpdate(BaseModel):
    business_name: str
    gst_number: str
    contact_number: str
    address: str
    status: str


class VendorResponse(BaseModel):
    id: int
    user_id: int
    business_name: str
    gst_number: str
    contact_number: str
    address: str
    status: str

    class Config:
        from_attributes = True