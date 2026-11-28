"""Reports - generate PDF/Excel activity reports (tenant-scoped)."""
import datetime as dt
import io

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import current_user, tenant_org
from ..models import ApplicationSession, Device, Employee, User

router = APIRouter(prefix="/api/reports", tags=["reports"])


def _org_data(db: Session, org_id: int):
    emps = db.query(Employee).filter(Employee.organization_id == org_id).all()
    sessions = db.query(ApplicationSession)\
        .filter(ApplicationSession.organization_id == org_id).all()
    return emps, sessions


@router.get("/activity.pdf")
def activity_pdf(db: Session = Depends(get_db), user: User = Depends(current_user)):
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    org = tenant_org(user)
    emps, sessions = _org_data(db, org)
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    c.setFont("Helvetica-Bold", 14)
    c.drawString(50, 800, "WorkPulse - Employee Activity Report")
    c.setFont("Helvetica", 9)
    c.drawString(50, 780, f"Organization #{org}   Generated: {dt.datetime.now():%Y-%m-%d %H:%M}")
    # aggregate app usage
    agg: dict[str, int] = {}
    for s in sessions:
        agg[s.app] = agg.get(s.app, 0) + (s.duration_secs or 0)
    y = 750
    c.setFont("Helvetica-Bold", 11)
    c.drawString(50, y, "Application usage (seconds)")
    y -= 20
    c.setFont("Helvetica", 9)
    for app, secs in sorted(agg.items(), key=lambda x: -x[1])[:40]:
        c.drawString(60, y, f"{app[:40]:<40} {secs}")
        y -= 14
        if y < 60:
            c.showPage()
            y = 800
    c.drawString(50, 40, f"Employees: {len(emps)}   Records: {len(sessions)}")
    c.save()
    buf.seek(0)
    return StreamingResponse(buf, media_type="application/pdf",
                             headers={"Content-Disposition":
                                      'attachment; filename="activity.pdf"'})


@router.get("/activity.xlsx")
def activity_xlsx(db: Session = Depends(get_db), user: User = Depends(current_user)):
    from openpyxl import Workbook

    org = tenant_org(user)
    emps, sessions = _org_data(db, org)
    wb = Workbook()
    ws = wb.active
    ws.title = "Activity"
    ws.append(["Employee", "Team", "App", "Day", "Seconds"])
    emp_map = {e.employee_id: e for e in emps}
    for s in sessions:
        e = emp_map.get(getattr(s, "employee_id", None))
        ws.append([e.name if e else "", e.team if e else "", s.app, s.day,
                   s.duration_secs])
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="activity.xlsx"'})