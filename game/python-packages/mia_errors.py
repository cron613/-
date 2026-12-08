"""Local structured diagnostics. No arguments, exception messages or letter text.

The JSONL journal also works in Ren'Py builds without _sqlite3. A desktop
Python can import it later using tools/mia_errors.py. Logging never raises.
"""
import json
import os
import threading
import time
import traceback

DB_NAME = "mia_errors.sqlite3"
JOURNAL_NAME = "mia_errors.jsonl"
SCHEMA = """
CREATE TABLE IF NOT EXISTS error_events (
    event_id TEXT PRIMARY KEY, session_id TEXT NOT NULL, occurred_at TEXT NOT NULL,
    source TEXT NOT NULL, function_name TEXT NOT NULL, exception_type TEXT NOT NULL,
    filename TEXT NOT NULL, line_number INTEGER NOT NULL, mong INTEGER NOT NULL,
    frames_json TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS error_function_time ON error_events(function_name, occurred_at);
CREATE VIEW IF NOT EXISTS error_summary AS
SELECT function_name, exception_type, COUNT(*) AS occurrences,
       MIN(occurred_at) AS first_seen, MAX(occurred_at) AS last_seen
FROM error_events GROUP BY function_name, exception_type;
"""
COLUMNS = ("event_id", "session_id", "occurred_at", "source", "function_name",
           "exception_type", "filename", "line_number", "mong", "frames_json")
INSERT = "INSERT OR IGNORE INTO error_events VALUES (" + ",".join("?" for _ in COLUMNS) + ")"


def insert_event(connection, event):
    connection.execute(INSERT, tuple(event[k] for k in COLUMNS))


def safe_frames(exc):
    """Only code locations; never format traceback source lines or local values."""
    if isinstance(exc, BaseException):
        stack = traceback.extract_tb(exc.__traceback__)
    else:
        stack = getattr(exc, "stack", ()) or ()  # Ren'Py TracebackException
    return [{"file": os.path.basename(f.filename.replace("\\", "/")),
             "line": int(f.lineno), "function": f.name} for f in stack][-24:]


class ErrorRecorder:
    def __init__(self, directory, sqlite_module="auto", max_bytes=4 * 1024 * 1024,
                 keep_rows=10000):
        self.directory = directory  # callable: savedir may not exist at init time
        self.session_id = os.urandom(16).hex()
        self.max_bytes, self.keep_rows = max_bytes, keep_rows
        self.lock = threading.RLock()
        self.sqlite = None
        if sqlite_module == "auto":
            try:
                import sqlite3
                self.sqlite = sqlite3
            except Exception:
                pass
        else:
            self.sqlite = sqlite_module

    def record(self, function_name, exc=None, source="exception", mong=0,
               filename="", line_number=0, exception_type=None):
        try:
            frames = safe_frames(exc) if exc is not None else []
            if frames:
                filename, line_number = frames[-1]["file"], frames[-1]["line"]
            exc_type = getattr(exc, "exc_type", None)
            event = dict(event_id=os.urandom(16).hex(), session_id=self.session_id,
                         occurred_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                         source=str(source)[:80], function_name=str(function_name)[:240],
                         exception_type=exception_type or (exc_type.__name__ if exc_type else
                                        type(exc).__name__ if exc is not None else "LoggedError"),
                         filename=os.path.basename(str(filename).replace("\\", "/")),
                         line_number=int(line_number), mong=int(mong or 0),
                         frames_json=json.dumps(frames, ensure_ascii=False))
            with self.lock:
                directory = self.directory() if callable(self.directory) else self.directory
                if not directory:
                    return False
                # Do not create arbitrary directories when savedir is unavailable.
                journal_ok = db_ok = False
                try:
                    path = os.path.join(directory, JOURNAL_NAME)
                    if os.path.exists(path) and os.path.getsize(path) >= self.max_bytes:
                        os.replace(path, path + ".old")
                    with open(path, "a", encoding="utf-8") as stream:
                        stream.write(json.dumps(event, ensure_ascii=False) + "\n")
                    journal_ok = True
                except Exception:
                    pass
                if self.sqlite is not None:
                    try:
                        connection = self.sqlite.connect(os.path.join(directory, DB_NAME), timeout=0.05)
                        try:
                            connection.executescript(SCHEMA)
                            with connection:
                                insert_event(connection, event)
                                connection.execute("DELETE FROM error_events WHERE rowid IN "
                                                   "(SELECT rowid FROM error_events ORDER BY rowid DESC LIMIT -1 OFFSET ?)",
                                                   (self.keep_rows,))
                            db_ok = True
                        finally:
                            connection.close()
                    except Exception:
                        pass
                return journal_ok or db_ok
        except Exception:
            return False
