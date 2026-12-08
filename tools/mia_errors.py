"""Import a Ren'Py error journal into SQLite; run fixed read-only reports."""
import argparse
import json
from pathlib import Path
import sqlite3
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game" / "python-packages"))
from mia_errors import DB_NAME, JOURNAL_NAME, SCHEMA, insert_event


def import_journals(directory, database):
    imported = rejected = 0
    with sqlite3.connect(database) as connection:
        connection.executescript(SCHEMA)
        for path in (directory / (JOURNAL_NAME + ".old"), directory / JOURNAL_NAME):
            if not path.exists():
                continue
            with path.open(encoding="utf-8") as stream:
                for line in stream:
                    try:
                        event = json.loads(line)
                        before = connection.total_changes
                        insert_event(connection, event)
                        imported += connection.total_changes - before
                    except (ValueError, KeyError, TypeError, sqlite3.IntegrityError):
                        rejected += 1
    return imported, rejected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="Game save directory containing mia_errors.jsonl")
    parser.add_argument("--database", type=Path)
    args = parser.parse_args()
    if not args.directory.is_dir():
        parser.error("Save directory does not exist")
    database = args.database or args.directory / DB_NAME
    imported, rejected = import_journals(args.directory, database)
    print("Imported: %d; rejected/partial: %d; database: %s" % (imported, rejected, database))
    with sqlite3.connect(database) as connection:
        for row in connection.execute("SELECT function_name, exception_type, occurrences, last_seen "
                                      "FROM error_summary ORDER BY occurrences DESC, function_name"):
            print("%s | %s | %s | %s" % row)
    return 1 if rejected else 0


if __name__ == "__main__":
    sys.exit(main())
