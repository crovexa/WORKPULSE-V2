"""Shared dependencies: current user, role guards, tenant scoping, audit."""
import uuid

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from .database import get_db
from .models import AuditLog, User
from .security import decode_token

oauth2 = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)


def current_user(token: str | None = Depends(oauth2),
                 db: Session = Depends(get_db)) -> User:
    cred_exc = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Not authenticated",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if not token:
        raise cred_exc
    try:
        data = decode_token(token)
    except Exception:
        raise cred_exc
    user = db.get(User, int(data.get("sub", 0)))
    if not user or user.status != "active":
        raise cred_exc
    return user


def require_roles(*roles: str):
    def _dep(user: User = Depends(current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status_code=403, detail="Insufficient role")
        return user
    return _dep


def tenant_org(user: User) -> int:
    """Organization scope for a non-holder user. Holder uses explicit org ids."""
    if user.role == "holder":
        raise HTTPException(status_code=400, detail="Holder must specify organization_id")
    return user.organization_id


def audit(db: Session, actor: str, action: str, target: str = "",
          reason: str = "", organization_id: int | None = None) -> None:
    db.add(AuditLog(
        organization_id=organization_id, actor=actor[:120], action=action[:80],
        target=target[:150], reason=reason[:255], correlation_id=uuid.uuid4().hex,
    ))
    db.commit()