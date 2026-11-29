"""WorkPulse API entrypoint.

Run:  uvicorn app.main:app --reload   (from services/api)
Docs: http://localhost:8000/docs
"""
import datetime as dt

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .database import Base, engine
from . import store  # noqa: F401 - register Setting table
from .migrate import run_migrations
from .routers import (
    agents,
    audit,
    auth,
    customers,
    employees,
    holder,
    ingestion,
    payments,
    releases,
    reports,
    storage,
    subscriptions,
)

Base.metadata.create_all(bind=engine)
run_migrations(engine)

app = FastAPI(title=settings.app_name, version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for r in (auth, holder, customers, employees, ingestion, subscriptions,
          payments, reports, agents, releases, storage, audit):
    app.include_router(r.router)


@app.get("/")
def root():
    return {"service": settings.app_name, "version": "2.0.0",
            "environment": settings.environment, "docs": "/docs"}


@app.get("/healthz")
def healthz():
    return {"ok": True, "ts": dt.datetime.now(dt.timezone.utc).isoformat()}