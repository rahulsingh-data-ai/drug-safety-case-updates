"""Load fictional case versions and expose their current state and history."""

import argparse
import csv
import json
import sqlite3
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load_cases(db, path):
    db.executescript((HERE / "schema.sql").read_text(encoding="utf-8"))
    counts = {"inserted": 0, "replayed": 0}
    with Path(path).open(newline="", encoding="utf-8") as stream, db:
        reader = csv.DictReader(stream)
        if reader.fieldnames != ["case_id", "version", "workflow_status", "received_utc"]:
            raise ValueError("Unexpected case delivery header")
        # Lock before looking for a prior version so concurrent deliveries serialize.
        db.execute("BEGIN IMMEDIATE")
        for line, row in enumerate(reader, 2):
            if None in row or not all(row.values()):
                raise ValueError(f"Incomplete case at line {line}")
            case_id = row["case_id"]
            version = int(row["version"])
            status = row["workflow_status"]
            received = datetime.strptime(row["received_utc"], "%Y-%m-%dT%H:%M:%SZ")
            received = received.strftime("%Y-%m-%dT%H:%M:%SZ")
            previous = db.execute(
                "SELECT workflow_status FROM case_history WHERE case_id = ? AND version = ?",
                (case_id, version),
            ).fetchone()
            if previous is None:
                db.execute("INSERT INTO case_history VALUES (?, ?, ?, ?)",
                           (case_id, version, status, received))
                counts["inserted"] += 1
            elif previous[0] == status:
                db.execute("""
                    UPDATE case_history SET first_received_utc = min(first_received_utc, ?)
                    WHERE case_id = ? AND version = ?
                """, (received, case_id, version))
                counts["replayed"] += 1
            else:
                raise ValueError(f"Conflicting payload for {case_id} version {version} at line {line}")
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=HERE / "data/delivery.csv")
    parser.add_argument("--db", default=":memory:", help="SQLite file to retain across runs")
    args = parser.parse_args()
    connection = sqlite3.connect(args.db)
    connection.row_factory = sqlite3.Row
    try:
        counts = load_cases(connection, args.input)
        history = connection.execute("SELECT * FROM case_history ORDER BY case_id, version")
        current = connection.execute("SELECT * FROM current_cases ORDER BY case_id")
        print(json.dumps({**counts, "current": [dict(r) for r in current],
                          "history": [dict(r) for r in history]}, indent=2))
    finally:
        connection.close()
