"""Idempotent column migrations.

`Base.metadata.create_all` creates missing TABLES but never adds columns to
existing tables (e.g. TiDB in production). This adds new columns if absent so
deploys are safe to re-run. Each ALTER is wrapped so a duplicate-column error is
ignored.
"""
from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine

# table -> list of (column, ddl_type)
NEW_COLUMNS = {
    "organizations": [
        ("address", "TEXT"),
    ],
    "payments": [
        ("billing_name", "VARCHAR(200) DEFAULT ''"),
        ("billing_company", "VARCHAR(200) DEFAULT ''"),
        ("billing_address", "TEXT"),
        ("billing_email", "VARCHAR(255) DEFAULT ''"),
        ("months", "INT DEFAULT 0"),
    ],
}


def run_migrations(engine: Engine) -> None:
    insp = inspect(engine)
    existing_tables = set(insp.get_table_names())
    with engine.begin() as conn:
        for table, cols in NEW_COLUMNS.items():
            if table not in existing_tables:
                continue  # create_all will build it fresh with all columns
            present = {c["name"] for c in insp.get_columns(table)}
            for name, ddl in cols:
                if name in present:
                    continue
                try:
                    conn.execute(text(
                        f"ALTER TABLE `{table}` ADD COLUMN `{name}` {ddl}"))
                    print(f"migrated: {table}.{name} added")
                except Exception as e:  # duplicate / race - safe to ignore
                    print(f"migrate skip {table}.{name}: {e}")