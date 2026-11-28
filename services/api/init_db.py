"""One-time TiDB/MySQL bootstrap: create the database + all tables.

Safe to re-run (uses IF NOT EXISTS). For SQLite this is a no-op beyond create_all.
"""
import re

import pymysql
from sqlalchemy import create_engine

from app.config import settings
from app.database import Base
import app.models  # noqa: F401 - register models


def _parse(url: str):
    m = re.match(r"mysql\+pymysql://(?P<user>[^:]+):(?P<pw>[^@]+)@"
                 r"(?P<host>[^:/]+):(?P<port>\d+)/(?P<db>[^?]+)", url)
    return m.groupdict()


def main():
    if not settings.database_url.startswith("mysql"):
        print("Not MySQL - using create_all only.")
        Base.metadata.create_all(bind=create_engine(settings.database_url))
        return
    p = _parse(settings.database_url)
    # connect WITHOUT the target db to create it
    conn = pymysql.connect(host=p["host"], port=int(p["port"]), user=p["user"],
                           password=p["pw"], ssl={"cert_reqs": 2},
                           connect_timeout=15)
    with conn.cursor() as cur:
        cur.execute(f"CREATE DATABASE IF NOT EXISTS `{p['db']}`")
    conn.close()
    print(f"Database `{p['db']}` ready. Creating tables...")
    engine = create_engine(settings.database_url)
    Base.metadata.create_all(bind=engine)
    print("All tables created on TiDB.")


if __name__ == "__main__":
    main()