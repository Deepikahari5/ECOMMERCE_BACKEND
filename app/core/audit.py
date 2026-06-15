from sqlalchemy.orm import Session
from app.models.audit_log import AuditLog

def log_action(
    db: Session,
    action: str,
    module: str,
    description: str,
    user_id: int = None,
    ip_address: str = None,
    status: str = "Success"
):
    log = AuditLog(
        user_id=user_id,
        action=action,
        module=module,
        description=description,
        ip_address=ip_address,
        status=status
    )
    db.add(log)
    db.commit()