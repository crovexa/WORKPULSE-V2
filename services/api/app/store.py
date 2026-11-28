"""Tiny persisted key/value store for platform-wide flags (e.g. maintenance).

Backed by the configured database so it survives restarts and works the same on
SQLite and TiDB. This is NOT for secrets - only low-sensitivity operational flags.
"""
import datetime as dt

from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base, SessionLocal


class Setting(Base):
    __tablename__ = "settings"
    key: Mapped[str] = mapped_column(String(80), primary_key=True)
    value: Mapped[str] = mapped_column(Text, default="")
    updated_at: Mapped[dt.datetime] = mapped_column(default=dt.datetime.utcnow)


def get(key: str, default: str = "") -> str:
    db = SessionLocal()
    try:
        row = db.get(Setting, key)
        return row.value if row else default
    finally:
        db.close()


def set(key: str, value: str) -> None:
    db = SessionLocal()
    try:
        row = db.get(Setting, key)
        if row:
            row.value = value
            row.updated_at = dt.datetime.utcnow()
        else:
            db.add(Setting(key=key, value=value))
        db.commit()
    finally:
        db.close()


def get_json(key: str, default=None):
    import json
    try:
        return json.loads(get(key, "{}"))
    except Exception:
        return default if default is not None else {}


def set_json(key: str, obj) -> None:
    import json
    set(key, json.dumps(obj))