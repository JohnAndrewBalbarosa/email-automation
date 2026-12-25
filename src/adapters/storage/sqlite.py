"""The one SQLite file: how it is opened and which tables it has."""
import sqlite3
from contextlib import closing
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS accounts(
  id INTEGER PRIMARY KEY, alias TEXT NOT NULL UNIQUE, provider TEXT NOT NULL, owner_hash TEXT UNIQUE);
CREATE TABLE IF NOT EXISTS drafts(
  id TEXT PRIMARY KEY, account_id INTEGER NOT NULL REFERENCES accounts(id), message_id TEXT NOT NULL UNIQUE,
  eml BLOB NOT NULL, eml_sha256 TEXT NOT NULL, token_hash TEXT NOT NULL, remote_draft_id TEXT NOT NULL DEFAULT '',
  remote_version TEXT NOT NULL DEFAULT '', delete_state TEXT CHECK(delete_state IN ('deleting', 'deleted')),
  delete_token_hash TEXT NOT NULL DEFAULT '', created_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS queue(
  draft_id TEXT PRIMARY KEY REFERENCES drafts(id), queued_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS attempts(
  id INTEGER PRIMARY KEY, draft_id TEXT NOT NULL REFERENCES drafts(id),
  kind TEXT NOT NULL CHECK(kind IN ('send', 'upload')),
  outcome TEXT NOT NULL CHECK(outcome IN ('sending', 'sent', 'not_sent', 'unknown')),
  error TEXT NOT NULL DEFAULT '', started_at REAL NOT NULL, ended_at REAL);
CREATE UNIQUE INDEX IF NOT EXISTS one_live_attempt ON attempts(draft_id, kind) WHERE outcome <> 'not_sent';
CREATE TABLE IF NOT EXISTS events(
  id INTEGER PRIMARY KEY, run_id TEXT NOT NULL, name TEXT NOT NULL, outcome TEXT NOT NULL,
  severity TEXT NOT NULL, details TEXT NOT NULL, at TEXT NOT NULL);
CREATE VIEW IF NOT EXISTS draft_status AS SELECT d.id, COALESCE(d.delete_state,
  (SELECT a.outcome FROM attempts a WHERE a.draft_id = d.id AND a.kind = 'send' AND a.outcome <> 'not_sent'),
  (SELECT 'queued' FROM queue q WHERE q.draft_id = d.id), 'draft') AS status FROM drafts d;
"""


class Sqlite:
    def __init__(self, path: Path) -> None:
        self.path = path

    def run(self, sql: str, values: tuple = ()) -> list[sqlite3.Row]:
        """One statement, one transaction."""
        return self.run_all([(sql, values)])

    def run_all(self, steps: list[tuple[str, tuple]]) -> list[sqlite3.Row]:
        """All steps or none. Gives the rows of the last one."""
        if not self.path.exists():
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.touch(mode=0o600)
        with closing(sqlite3.connect(self.path, timeout=10)) as base:
            base.row_factory = sqlite3.Row
            base.execute("PRAGMA foreign_keys = ON")
            base.executescript(SCHEMA)
            rows: list[sqlite3.Row] = []
            with base:
                for sql, values in steps:
                    rows = base.execute(sql, values).fetchall()
            return rows
