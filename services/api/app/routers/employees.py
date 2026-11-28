"""Employee and device management (tenant-scoped for HR users)."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import audit, current_user, tenant_org
from ..models import AgentEvent, ApplicationSession, BrowserEvent, Device, Employee, Organization, User
from ..schemas import DeviceOut, EmployeeCreate, EmployeeOut

router = APIRouter(prefix="/api", tags=["employees"])


def _check_seat(db: Session, org_id: int) -> None:
    org = db.get(Organization, org_id)
    used = db.query(Employee).filter(Employee.organization_id == org_id).count()
    if org and used >= org.seat_limit:
        raise HTTPException(status_code=403, detail="Seat limit reached for plan")


@router.get("/employees", response_model=list[EmployeeOut])
def list_employees(db: Session = Depends(get_db), user: User = Depends(current_user)):
    org = tenant_org(user)
    return db.query(Employee).filter(Employee.organization_id == org).all()


@router.post("/employees", response_model=EmployeeOut)
def create_employee(body: EmployeeCreate, db: Session = Depends(get_db),
                    user: User = Depends(current_user)):
    org = tenant_org(user)
    _check_seat(db, org)
    emp = Employee(organization_id=org, name=body.name, email=body.email, team=body.team)
    db.add(emp)
    db.commit()
    db.refresh(emp)
    audit(db, user.email, "employee.created", str(emp.employee_id), organization_id=org)
    return emp


@router.get("/devices", response_model=list[DeviceOut])
def list_devices(db: Session = Depends(get_db), user: User = Depends(current_user)):
    org = tenant_org(user)
    return db.query(Device).filter(Device.organization_id == org).all()


@router.get("/activity/summary")
def activity_summary(db: Session = Depends(get_db), user: User = Depends(current_user)):
    """Per-employee device + online counts for the HR dashboard."""
    org = tenant_org(user)
    devices = db.query(Device).filter(Device.organization_id == org).all()
    online = sum(1 for d in devices if d.status == "online")
    return {"organization_id": org, "devices": len(devices), "online": online,
            "employees": db.query(Employee).filter(Employee.organization_id == org).count()}


@router.get("/activity/live")
def activity_live(limit: int = 25, db: Session = Depends(get_db),
                  user: User = Depends(current_user)):
    """Real-time merged feed: latest app usage + browser + agent events.

    Each item is normalized to {ts, device, type, app, detail}. Ordered newest
    first. Powers the HR dashboard live wall (polled every few seconds).
    """
    org = tenant_org(user)
    limit = max(1, min(int(limit), 100))
    idmap = {d.device_id: d.identity for d in
             db.query(Device).filter(Device.organization_id == org).all()}

    items: list[dict] = []

    for s in db.query(ApplicationSession).filter(
            ApplicationSession.organization_id == org)\
            .order_by(ApplicationSession.session_id.desc()).limit(limit).all():
        items.append({"ts": str(s.day), "device": idmap.get(s.device_id, "?"),
                      "type": "app", "app": s.app,
                      "detail": f"{s.duration_secs}s"})

    for b in db.query(BrowserEvent).filter(BrowserEvent.organization_id == org)\
            .order_by(BrowserEvent.event_id.desc()).limit(limit).all():
        items.append({"ts": b.ts.isoformat() if b.ts else "",
                      "device": idmap.get(b.device_id, "?"),
                      "type": b.kind, "app": "Browser",
                      "detail": b.title or b.detail})

    for e in db.query(AgentEvent).filter(AgentEvent.organization_id == org)\
            .order_by(AgentEvent.event_id.desc()).limit(limit).all():
        items.append({"ts": e.ts.isoformat() if e.ts else "",
                      "device": idmap.get(e.device_id, "?"),
                      "type": "event", "app": e.event_type, "detail": ""})

    items.sort(key=lambda x: x["ts"], reverse=True)
    return items[:limit]


@router.get("/activity/records")
def activity_records(device: str = "", day: str = "", limit: int = 200,
                     db: Session = Depends(get_db), user: User = Depends(current_user)):
    """Per-device history for the HR console worker-detail view.

    Merges app sessions + browser + agent events for one device (optionally one
    day), newest first. `device` is the device identity (e.g. USER@HOST).
    """
    org = tenant_org(user)
    limit = max(1, min(int(limit), 1000))
    dev = db.query(Device).filter(Device.organization_id == org,
                                  Device.identity == device).first()
    if not dev:
        return []
    items: list[dict] = []

    q = db.query(ApplicationSession)
    q = q.filter(ApplicationSession.organization_id == org,
                 ApplicationSession.device_id == dev.device_id)
    if day:
        q = q.filter(ApplicationSession.day == day)
    for s in q.order_by(ApplicationSession.session_id.desc()).limit(limit).all():
        items.append({"ts": s.day, "type": "app", "app": s.app,
                      "detail": f"{s.duration_secs}s"})

    for b in db.query(BrowserEvent).filter(BrowserEvent.organization_id == org,
                                           BrowserEvent.device_id == dev.device_id)\
            .order_by(BrowserEvent.event_id.desc()).limit(limit).all():
        items.append({"ts": b.ts.isoformat() if b.ts else "", "type": b.kind,
                      "app": "Browser", "detail": b.title or b.detail})

    for e in db.query(AgentEvent).filter(AgentEvent.organization_id == org,
                                         AgentEvent.device_id == dev.device_id)\
            .order_by(AgentEvent.event_id.desc()).limit(limit).all():
        items.append({"ts": e.ts.isoformat() if e.ts else "", "type": "event",
                      "app": e.event_type, "detail": ""})

    items.sort(key=lambda x: x["ts"], reverse=True)
    return items[:limit]