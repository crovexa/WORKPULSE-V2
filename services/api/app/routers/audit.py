"""Audit trail viewer (tamper-evident records of privileged actions)."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import current_user
from ..models import AuditLog, User
from ..schemas import AuditOut

router = APIRouter(prefix="/api/audit", tags=["audit"])


@router.get("/", response_model=list[AuditOut])
def list_audit(db: Session = Depends(get_db), user: User = Depends(current_user)):
    q = db.query(AuditLog)
    if user.role != "holder":
        q = q.filter(AuditLog.organization_id == user.organization_id)
    return q.order_by(AuditLog.log_id.desc()).limit(200).all()