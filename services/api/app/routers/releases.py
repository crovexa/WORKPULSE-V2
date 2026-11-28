"""Signed release management and authorized package download."""
import hashlib

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..deps import audit, current_user, require_roles
from ..models import AgentRelease, User
from ..schemas import ReleaseCreate, ReleaseOut

router = APIRouter(prefix="/api/releases", tags=["releases"])


@router.get("/", response_model=list[ReleaseOut])
def list_releases(db: Session = Depends(get_db), user: User = Depends(current_user)):
    return db.query(AgentRelease).order_by(AgentRelease.release_id.desc()).all()


@router.post("/", response_model=ReleaseOut)
def create_release(body: ReleaseCreate, db: Session = Depends(get_db),
                   holder: User = Depends(require_roles("holder"))):
    rel = AgentRelease(**body.model_dump())
    db.add(rel)
    db.commit()
    db.refresh(rel)
    audit(db, holder.email, "release.created", f"{rel.platform} {rel.version}")
    return rel


@router.get("/{release_id}/download")
def download(release_id: int, db: Session = Depends(get_db),
             user: User = Depends(current_user)):
    """Authorized download. Verifies hash before serving (integrity)."""
    rel = db.get(AgentRelease, release_id)
    if not rel or not rel.object_key:
        raise HTTPException(status_code=404, detail="Release/package not found")
    path = f"{settings.storage_local_dir}/{rel.object_key}"
    # integrity check: verify SHA-256 if recorded
    if rel.sha256:
        h = hashlib.sha256()
        try:
            with open(path, "rb") as f:
                for chunk in iter(lambda: f.read(8192), b""):
                    h.update(chunk)
            if h.hexdigest() != rel.sha256:
                raise HTTPException(status_code=500, detail="Package integrity check failed")
        except FileNotFoundError:
            raise HTTPException(status_code=404, detail="Package file missing")
    audit(db, user.email, "release.download", str(release_id),
          organization_id=user.organization_id)
    return FileResponse(path, filename=f"{rel.platform}-{rel.version}.pkg")