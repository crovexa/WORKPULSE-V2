"""Agent management: health inventory, controlled maintenance (holder only)."""
import datetime as dt

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import audit, current_user
from ..models import AgentHealth, User

router = APIRouter(prefix="/api/agents", tags=["agents"])


@router.get("/")
def list_agents(db: Session = Depends(get_db), user: User = Depends(current_user)):
    # holder sees all; hr sees only their org
    q = db.query(AgentHealth)
    if user.role != "holder":
        q = q.filter(AgentHealth.organization_id == user.organization_id)
    rows = []
    for a in q.all():
        rows.append({
            "agent_id": a.agent_id, "organization_id": a.organization_id,
            "platform": a.platform, "version": a.version, "status": a.status,
            "last_heartbeat": a.last_heartbeat, "diagnostic": a.diagnostic,
        })
    return rows


@router.post("/{agent_id}/heartbeat")
def heartbeat(agent_id: str, body: dict, db: Session = Depends(get_db)):
    """Agents report health. Non-sensitive diagnostics only."""
    a = db.get(AgentHealth, agent_id)
    if not a:
        a = AgentHealth(agent_id=agent_id,
                        organization_id=int(body.get("organization_id", 0) or 0))
        db.add(a)
    a.platform = str(body.get("platform", a.platform))[:20]
    a.version = str(body.get("version", a.version))[:30]
    a.status = str(body.get("status", "healthy"))[:20]
    a.diagnostic = str(body.get("diagnostic", ""))[:1000]
    a.last_heartbeat = dt.datetime.now(dt.timezone.utc)
    db.add(a)
    db.commit()
    return {"ok": True}


@router.post("/{agent_id}/maintenance")
def maintenance(agent_id: str, body: dict, db: Session = Depends(get_db),
                user: User = Depends(current_user)):
    """Controlled repair action - holder/authorized only, always audited."""
    if user.role not in ("holder",):
        raise HTTPException(status_code=403, detail="Holder role required")
    action = str(body.get("action", "restart"))[:40]
    a = db.get(AgentHealth, agent_id)
    if not a:
        raise HTTPException(status_code=404, detail="Agent not found")
    audit(db, user.email, f"agent.{action}", agent_id,
          str(body.get("reason", "")), organization_id=a.organization_id)
    return {"ok": True, "agent_id": agent_id, "action": action,
            "note": "queued for the agent's next check-in"}