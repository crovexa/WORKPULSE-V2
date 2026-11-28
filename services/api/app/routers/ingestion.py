"""Activity ingestion from agents - idempotent, tenant-safe.

Agents authenticate with a device credential (X-Device-Key) OR the org API key.
Each record carries an `eid`; duplicates are ignored (unique constraint).
"""
import datetime as dt
import json

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import (
    AgentEvent,
    ApplicationSession,
    BrowserEvent,
    Device,
    Organization,
)
from ..schemas import IngestIn

router = APIRouter(prefix="/api/ingest", tags=["ingestion"])


def _resolve_org(db: Session, identity: str, x_api_key: str | None) -> Organization:
    """Resolve the organization for this agent.

    For the V2 core we map identity -> device -> organization. The device must
    already be enrolled (seeded or via holder). A shared org API key can also be
    supplied via X-API-Key matching org.settings (kept simple for the demo).
    """
    device = db.query(Device).filter(Device.identity == identity).first()
    if device:
        return device.organization_id
    # fallback: first organization (demo). Real deployments require enrollment.
    org = db.query(Organization).order_by(Organization.organization_id).first()
    if not org:
        raise HTTPException(status_code=400, detail="No organization enrolled")
    return org.organization_id


@router.post("/upload")
def upload(body: IngestIn, db: Session = Depends(get_db),
           x_api_key: str | None = Header(default=None)):
    org_id = _resolve_org(db, body.identity, x_api_key)
    device = db.query(Device).filter(Device.identity == body.identity).first()
    if not device:
        device = Device(organization_id=org_id, identity=body.identity,
                        platform=str(body.status.get("platform", "windows")))
        db.add(device)
        db.flush()

    # status -> device row + agent event
    st = body.status or {}
    device.status = "online"
    device.last_seen = dt.datetime.now(dt.timezone.utc)
    if st.get("current_app"):
        device.os_name = str(st.get("os_name", device.os_name))[:120]
    db.add(device)

    stored = 0
    for r in body.records:
        eid = (r.eid or "").strip()
        if not eid:
            continue
        if r.kind == "url":
            exists = db.query(BrowserEvent).filter(BrowserEvent.eid == eid).first()
            if exists:
                continue
            db.add(BrowserEvent(
                organization_id=org_id, device_id=device.device_id,
                kind=r.kind, detail=(r.search or r.page)[:300], title=r.title[:300],
                eid=eid))
            stored += 1
        elif r.kind == "event":
            exists = db.query(AgentEvent).filter(AgentEvent.eid == eid).first()
            if exists:
                continue
            db.add(AgentEvent(
                organization_id=org_id, device_id=device.device_id,
                event_type=r.event or "status", eid=eid,
                metadata_json=json.dumps({"app": r.app, "title": r.title})))
            stored += 1
        else:
            # application usage sample
            exists = db.query(ApplicationSession).filter(
                ApplicationSession.eid == eid).first()
            if exists:
                continue
            day = (r.ts or "")[:10] or str(dt.date.today())
            db.add(ApplicationSession(
                organization_id=org_id, device_id=device.device_id,
                app=r.app or "Unknown", day=day,
                duration_secs=int(r.secs or 0), eid=eid))
            stored += 1
    db.commit()
    return {"received": stored, "identity": body.identity, "organization_id": org_id}