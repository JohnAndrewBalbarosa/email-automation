"""The event log. Records arrive already redacted."""
import json
import sqlite3
import sys

from adapters.storage.sqlite import Sqlite

KEEP = 20000


class EventLog:
    def __init__(self, base: Sqlite) -> None:
        self.base = base

    def emit(self, record: dict) -> None:
        """A broken log must not change what happened to the mail, so it only warns."""
        details = json.dumps(record["details"], separators=(",", ":"))
        try:
            self.base.run(
                "INSERT INTO events(run_id, name, outcome, severity, details, at) VALUES(?,?,?,?,?,?)",
                (record["run_id"], record["name"], record["outcome"], record["severity"], details, record["at"]))
            self.base.run("DELETE FROM events WHERE id <= (SELECT MAX(id) FROM events) - ?", (KEEP,))
        except (sqlite3.Error, OSError) as error:
            print(f"The event log could not be written ({type(error).__name__}).", file=sys.stderr)
