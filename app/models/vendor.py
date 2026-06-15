from sqlalchemy import Column, Integer, String, ForeignKey
from sqlalchemy.orm import relationship
from app.database import Base

class Vendor(Base):
    __tablename__ = "vendors"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    business_name = Column(String(255), nullable=False)
    gst_number = Column(String(100), nullable=False)
    contact_number = Column(String(20), nullable=False)
    address = Column(String(500), nullable=False)

    products = relationship("Product", back_populates="vendor")