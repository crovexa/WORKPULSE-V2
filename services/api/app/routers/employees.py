"""Employee and device management (tenant-scoped for HR users)."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import audit, current_user, tenant_org
from ..models import Device, Employee, Organization, User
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