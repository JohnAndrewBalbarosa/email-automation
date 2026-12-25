"""Drafts and everything that was tried with them."""
import sqlite3
import time

from adapters.storage.sqlite import Sqlite
from machine.job import Binding


class MailStore:
    def __init__(self, base: Sqlite) -> None:
        self.base = base

    def draft(self, draft_id: str) -> dict:
        rows = self.base.run(
            "SELECT d.*, a.alias AS account, a.provider, s.status FROM drafts d "
            "JOIN accounts a ON a.id = d.account_id JOIN draft_status s ON s.id = d.id WHERE d.id = ?", (draft_id,))
        if not rows:
            raise ValueError("There is no draft with this id.")
        upload = self.base.run(
            "SELECT id, outcome, error, started_at FROM attempts WHERE draft_id = ? AND kind = 'upload' "
            "AND outcome <> 'not_sent'", (draft_id,))
        send = self.base.run("SELECT id, outcome, error, started_at FROM attempts WHERE draft_id = ? AND kind = 'send' "
                             "AND outcome <> 'not_sent'", (draft_id,))
        return {**dict(rows[0]), "upload": dict(upload[0]) if upload else {}, "send": dict(send[0]) if send else {}}

    def owners(self) -> dict[str, str]:
        rows = self.base.run("SELECT alias, owner_hash FROM accounts WHERE owner_hash IS NOT NULL")
        return {row["alias"]: row["owner_hash"] for row in rows}

    def save_owner(self, binding: Binding, owner_hash: str) -> None:
        self.base.run("INSERT INTO accounts(alias, provider, owner_hash) VALUES(?, ?, ?) "
                      "ON CONFLICT(alias) DO UPDATE SET owner_hash = excluded.owner_hash",
                      (binding.account, binding.provider, owner_hash))

    def save_draft(self, draft: dict, binding: Binding) -> None:
        self.base.run_all([
            ("INSERT INTO accounts(alias, provider) VALUES(?, ?) ON CONFLICT(alias) DO NOTHING",
             (binding.account, binding.provider)),
            # No row matches when the account was set up again with another provider; the insert below then fails.
            ("INSERT INTO drafts(id, account_id, message_id, eml, eml_sha256, token_hash, created_at) "
             "VALUES(?, (SELECT id FROM accounts WHERE alias = ? AND provider = ?), ?, ?, ?, ?, ?)",
             (draft["id"], binding.account, binding.provider, draft["message_id"], draft["eml"],
              draft["eml_sha256"], draft["token_hash"], time.time()))])

    def start_attempt(self, draft_id: str, kind: str) -> int:
        """Taken before the call. The table allows one live attempt, so two runs cannot both get it."""
        try:
            return self.base.run(
                "INSERT INTO attempts(draft_id, kind, outcome, started_at) "
                "SELECT id, ?, 'sending', ? FROM draft_status WHERE id = ? AND status = 'draft' RETURNING id",
                (kind, time.time(), draft_id))[0]["id"]
        except (sqlite3.IntegrityError, IndexError) as error:
            raise ValueError("Another run is already working on this draft.") from error

    def join_queue(self, draft_id: str) -> None:
        self.base.run("INSERT INTO queue(draft_id, queued_at) SELECT id, ? FROM draft_status "
                      "WHERE id = ? AND status = 'draft'", (time.time(), draft_id))

    def leave_queue(self, draft_id: str) -> None:
        self.base.run("DELETE FROM queue WHERE draft_id = ?", (draft_id,))

    def claim_send(self, draft_id: str, most: int, seconds: int) -> int | None:
        """One INSERT takes the mail and a place in the rate limit of its account, or takes nothing."""
        now = time.time()
        try:
            rows = self.base.run(
                "INSERT INTO attempts(draft_id, kind, outcome, started_at) SELECT s.id, 'send', 'sending', ? "
                "FROM draft_status s JOIN drafts d ON d.id = s.id WHERE s.id = ? AND s.status = 'queued' AND "
                "(SELECT COUNT(*) FROM attempts a JOIN drafts other ON other.id = a.draft_id WHERE a.kind = 'send' "
                "AND other.account_id = d.account_id AND a.error <> 'not_started' AND a.started_at > ?) < ? "
                "RETURNING id", (now, draft_id, now - seconds, most))
        except sqlite3.IntegrityError as error:
            raise ValueError("Another run is already sending this draft.") from error
        if not rows:
            if self.draft(draft_id)["status"] != "queued":
                raise ValueError("The draft changed in the meantime, so it was not sent.")
            return None
        self.leave_queue(draft_id)
        return rows[0]["id"]

    def finish_attempt(self, attempt: int, outcome: str, error: str, remote: dict) -> None:
        steps = [("UPDATE attempts SET outcome = ?, error = ?, ended_at = ? WHERE id = ?",
                  (outcome, error, time.time(), attempt))]
        if remote:
            steps.append(("UPDATE drafts SET remote_draft_id = ?, remote_version = ? "
                          "WHERE id = (SELECT draft_id FROM attempts WHERE id = ?)",
                          (remote["remote_id"], remote["version"], attempt)))
        self.base.run_all(steps)

    def ask_delete(self, draft_id: str, token_hash: str) -> None:
        self.base.run("UPDATE drafts SET delete_token_hash = ? WHERE id = ?", (token_hash, draft_id))

    def mark_deleting(self, draft_id: str) -> None:
        """Checked again in the same step, so a draft that was just queued or sent is left alone."""
        if not self.base.run("UPDATE drafts SET delete_state = 'deleting' WHERE id = ? AND "
                             "(SELECT status FROM draft_status WHERE id = drafts.id) IN ('draft', 'queued', 'deleting') "
                             "RETURNING id", (draft_id,)):
            raise ValueError("The draft changed in the meantime, so it was not deleted.")

    def mark_deleted(self, draft_id: str) -> None:
        self.base.run("UPDATE drafts SET delete_state = 'deleted' WHERE id = ?", (draft_id,))
