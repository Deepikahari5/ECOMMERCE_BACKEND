from sqlalchemy import Column, Integer, String, ForeignKey, DateTime
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base

class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    action = Column(String(100), nullable=False)
    module = Column(String(100), nullable=False)
    description = Column(String(500), nullable=False)
    ip_address = Column(String(50), nullable=True)
    status = Column(String(50), nullable=False, default="Success")
    created_at = Column(DateTime, server_default=func.now())

    user = relationship("User", back_populates="audit_logs")