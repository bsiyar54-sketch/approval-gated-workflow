"""An approval gate for a fictional ticket-routing workflow."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3


class Refused(Exception):
    """The requested state change is not permitted."""


def operate(database, command, ticket_id, category=None):
    if command != "status" and not ticket_id:
        raise Refused("ticket ID is required")
    with closing(sqlite3.connect(database, isolation_level=None)) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        db.executescript("""
            CREATE TABLE IF NOT EXISTS tickets (
                id TEXT PRIMARY KEY,
                category TEXT NOT NULL,
                destination TEXT NOT NULL,
                state TEXT NOT NULL CHECK (state IN ('pending', 'approved', 'rejected', 'completed'))
            );
            CREATE TABLE IF NOT EXISTS routed (
                ticket_id TEXT PRIMARY KEY REFERENCES tickets(id),
                destination TEXT NOT NULL
            );
        """)
        db.execute("BEGIN IMMEDIATE")
        try:
            row = db.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
            if command == "submit":
                destination = {"billing": "accounts", "technical": "support"}.get(category)
                if destination is None:
                    raise Refused("unsupported category")
                if row is None:
                    db.execute("INSERT INTO tickets VALUES (?, ?, ?, 'pending')",
                               (ticket_id, category, destination))
                    result = {"state": "pending", "destination": destination}
                elif category == row["category"]:
                    result = {"state": row["state"], "duplicate": True}
                else:
                    raise Refused("ticket ID already belongs to a different request")
            elif row is None:
                raise Refused("unknown ticket")
            elif command == "status":
                effect = db.execute("SELECT destination FROM routed WHERE ticket_id = ?",
                                    (ticket_id,)).fetchone()
                result = dict(row) | {"routed": None if effect is None else effect["destination"]}
            elif command in {"approve", "reject"}:
                state = {"approve": "approved", "reject": "rejected"}[command]
                if row["state"] == state:
                    result = {"state": state, "duplicate": True}
                elif row["state"] != "pending":
                    raise Refused(f"cannot {command} a {row['state']} ticket")
                else:
                    db.execute("UPDATE tickets SET state = ? WHERE id = ?", (state, ticket_id))
                    result = {"state": state}
            elif command == "run":
                if row["state"] == "completed":
                    result = {"state": "completed", "duplicate": True}
                elif row["state"] != "approved":
                    raise Refused(f"cannot run a {row['state']} ticket")
                else:
                    db.execute("INSERT INTO routed VALUES (?, ?)", (ticket_id, row["destination"]))
                    db.execute("UPDATE tickets SET state = 'completed' WHERE id = ?", (ticket_id,))
                    result = {"state": "completed", "destination": row["destination"]}
            else:
                raise Refused("unknown command")
            db.commit()
            return result
        except Exception:
            db.rollback()
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default=Path("workflow.db"), type=Path)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("submit", "approve", "reject", "run", "status"):
        sub = commands.add_parser(name)
        sub.add_argument("ticket_id")
        if name == "submit":
            sub.add_argument("category", choices=("billing", "technical"))
    args = parser.parse_args()
    try:
        answer = operate(args.db, args.command, args.ticket_id, getattr(args, "category", None))
    except Refused as exc:
        print(json.dumps({"refused": str(exc)}))
        return 2
    except sqlite3.Error as exc:
        print(json.dumps({"error": str(exc)}))
        return 1
    print(json.dumps(answer))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
