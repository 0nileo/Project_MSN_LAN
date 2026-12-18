"""Issue a one-time code locally for an account locked during restoration."""

import argparse
from pathlib import Path

from server.database import connect
from server.identity import issue_recovery_code


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", required=True, type=Path)
    parser.add_argument("--login", required=True)
    args = parser.parse_args()
    if not args.database.is_file():
        parser.error("La base no existe.")
    with connect(args.database) as db:
        try:
            print(issue_recovery_code(db, args.login))
        except ValueError as exc:
            parser.error(str(exc))


if __name__ == "__main__":
    main()
