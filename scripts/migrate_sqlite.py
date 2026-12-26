"""Copy a stopped MyFlow SQLite database to an empty PostgreSQL database."""
import argparse
import os
from pathlib import Path

from myflow.store import Store


TABLES = {
    "workflows": ("owner", "id", "revision", "graph", "published", "created"),
    "runs": ("owner", "id", "state", "created"),
    "credits": ("id", "model", "amount", "status", "created", "evidence"),
    "session_keys": ("id", "secret"),
    "live_requests": ("minute", "scope", "count"),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sqlite_backup", type=Path)
    args = parser.parse_args()
    url = os.environ.get("DATABASE_URL", "")
    if not url.startswith(("postgresql://", "postgres://")) or not args.sqlite_backup.is_file():
        parser.error("Provide an existing SQLite backup and set DATABASE_URL to PostgreSQL")
    source, target = Store(args.sqlite_backup), Store(url)
    with source.transaction() as backup, target.transaction() as destination:
        if any(destination.execute(f"SELECT 1 FROM {table} LIMIT 1").fetchone()
               for table in TABLES):
            parser.error("Target already contains application state. Use an unstarted, empty database.")
        for table, columns in TABLES.items():
            names = ",".join(columns)
            placeholders = ",".join("?" for _ in columns)
            for row in backup.execute(f"SELECT {names} FROM {table}"):
                destination.execute(f"INSERT INTO {table} ({names}) VALUES ({placeholders})", tuple(row))
    print("Migrated workflows, runs, credit reservations, sessions and rate counters.")


if __name__ == "__main__":
    main()
