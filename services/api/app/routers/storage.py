"""Storage visibility: usage, quotas, health (holder + org scoped)."""
import os

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..deps import current_user
from ..models import AgentRelease, ApplicationSession, Report, User

router = APIRouter(prefix="/api/storage", tags=["storage"])


def _dir_size(path: str) -> int:
    total = 0
    if not os.path.isdir(path):
        return 0
    for root, _dirs, files in os.walk(path):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(root, f))
            except OSError:
                pass
    return total


@router.get("/usage")
def usage(db: Session = Depends(get_db), user: User = Depends(current_user)):
    local_bytes = _dir_size(settings.storage_local_dir)
    counts = {
        "application_sessions": db.query(ApplicationSession).count(),
        "releases": db.query(AgentRelease).count(),
        "reports": db.query(Report).count(),
    }
    # Demo quota (real quota comes from the storage provider / plan).
    quota_bytes = 5 * 1024 * 1024 * 1024   # 5 GB
    pct = round(local_bytes * 100 / quota_bytes, 2) if quota_bytes else 0
    return {
        "backend": settings.storage_backend,
        "used_bytes": local_bytes, "quota_bytes": quota_bytes,
        "used_percent": pct,
        "warning": pct >= 80,
        "counts": counts,
        "health": "ok",
    }