from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime

from app.database import get_db
from app.models.audit_log import AuditLog
from app.schemas.audit_log import AuditLogResponse
from app.core.security import get_current_user
from app.core.rbac import (
    require_super_admin,
    require_vendor,
    require_customer,
    require_vendor_or_admin,
    require_roles
)
router = APIRouter(
    prefix="/audit-logs",
    tags=["Audit Logs"]
)


@router.get("/", response_model=List[AuditLogResponse])
def get_all_logs(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
    module: Optional[str] = Query(None, description="Filter by module"),
    action: Optional[str] = Query(None, description="Filter by action"),
    status: Optional[str] = Query(None, description="Filter by status"),
    user_id: Optional[int] = Query(None, description="Filter by user"),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100)
):
    if current_user["role"] != "Admin":
        raise HTTPException(status_code=403, detail="Admin only")

    query = db.query(AuditLog)

    if module:
        query = query.filter(AuditLog.module == module)
    if action:
        query = query.filter(AuditLog.action == action)
    if status:
        query = query.filter(AuditLog.status == status)
    if user_id:
        query = query.filter(AuditLog.user_id == user_id)

    total = query.count()
    logs = query.order_by(
        AuditLog.created_at.desc()
    ).offset((page - 1) * limit).limit(limit).all()

    return logs


@router.get("/my-logs", response_model=List[AuditLogResponse])
def get_my_logs(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100)
):
    logs = db.query(AuditLog).filter(
        AuditLog.user_id == current_user["id"]
    ).order_by(
        AuditLog.created_at.desc()
    ).offset((page - 1) * limit).limit(limit).all()

    return logs


@router.get("/summary")
def get_logs_summary(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    if current_user["role"] != "Admin":
        raise HTTPException(status_code=403, detail="Admin only")

    total_logs = db.query(AuditLog).count()

    success_logs = db.query(AuditLog).filter(
        AuditLog.status == "Success"
    ).count()

    failed_logs = db.query(AuditLog).filter(
        AuditLog.status == "Failed"
    ).count()

    # Logs by module
    modules = ["Auth", "Vendor", "Product", "Order", "Payment", "Cart"]
    logs_by_module = {}
    for module in modules:
        count = db.query(AuditLog).filter(
            AuditLog.module == module
        ).count()
        logs_by_module[module] = count

    # Logs by action
    actions = ["LOGIN", "REGISTER", "CREATE", "UPDATE", "DELETE", "PAYMENT"]
    logs_by_action = {}
    for action in actions:
        count = db.query(AuditLog).filter(
            AuditLog.action == action
        ).count()
        logs_by_action[action] = count

    # Recent failed attempts
    recent_failures = db.query(AuditLog).filter(
        AuditLog.status == "Failed"
    ).order_by(
        AuditLog.created_at.desc()
    ).limit(5).all()

    return {
        "total_logs": total_logs,
        "success_logs": success_logs,
        "failed_logs": failed_logs,
        "logs_by_module": logs_by_module,
        "logs_by_action": logs_by_action,
        "recent_failures": [
            {
                "id": log.id,
                "action": log.action,
                "module": log.module,
                "description": log.description,
                "created_at": log.created_at
            }
            for log in recent_failures
        ]
    }


@router.delete("/{log_id}")
def delete_log(
    log_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    if current_user["role"] != "Admin":
        raise HTTPException(status_code=403, detail="Admin only")

    log = db.query(AuditLog).filter(AuditLog.id == log_id).first()
    if not log:
        raise HTTPException(status_code=404, detail="Log not found")

    db.delete(log)
    db.commit()
    return {"message": "Log deleted successfully"}


@router.delete("/")
def clear_all_logs(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    if current_user["role"] != "Admin":
        raise HTTPException(status_code=403, detail="Admin only")

    db.query(AuditLog).delete()
    db.commit()
    return {"message": "All logs cleared successfully"}