"""Run a read-only SQL lab against a fresh in-memory fixture."""
import argparse
from contextlib import closing
import json
from .checks import exposure, incident
from .fixtures import SQL, offline


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--viewer", default="pm-1", help="Simulated local identity")
    parser.add_argument("--week", choices=("2027-01-08", "2027-01-15"), default="2027-01-15")
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("exposure").add_argument("ids", nargs="+")
    thread = actions.add_parser("incident")
    thread.add_argument("account")
    thread.add_argument("thread")
    actions.add_parser("exercise")
    args = parser.parse_args()
    with closing(offline()) as db:
        if args.action == "exercise":
            sql = (SQL / "exercise.sql").read_text()
            result = [dict(row) for row in db.execute(sql, (args.viewer, args.week))]
        elif args.action == "incident":
            result = incident(db, args.viewer, args.week, args.account, args.thread)
        else:
            result = exposure(db, args.viewer, args.week, args.ids)
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
