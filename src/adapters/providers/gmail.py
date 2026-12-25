"""Gmail, over its own API."""
from email import policy
from email.parser import BytesParser
from email.utils import getaddresses
from typing import Any

from adapters.providers.base import NO_DRAFT, Mailbox
from ports.errors import CallFailed

LABELS = {"inbox": "INBOX", "sent": "SENT", "drafts": "DRAFT", "trash": "TRASH", "spam": "SPAM"}

NEWEST = 25
CLOCKS_DIFFER = 120  # Seconds between the clock here and the one of Google.


def _content(eml: bytes) -> tuple:
    mail = BytesParser(policy=policy.default).parsebytes(eml)
    people = sorted(address.lower() for _, address in getaddresses([str(mail.get(name, "")) for name in ("To", "Cc")]) if address)
    text = mail.get_body(("plain", "html"))
    files = sorted(str(part.get_filename()) for part in mail.iter_attachments())
    return people, " ".join(str(mail["Subject"]).split()), " ".join(text.get_content().split()) if text else "", files


class Gmail(Mailbox):
    backend = "gmail"
    native_api = "Gmail REST API"
    mailbox_model = "labels"
    host = "accounts.google.com"
    endpoints = {"authorization": "https://accounts.google.com/o/oauth2/v2/auth",
                 "token": "https://oauth2.googleapis.com/token"}
    scopes = ("https://mail.google.com/",)
    extras = {"access_type": "offline", "prompt": "consent"}
    # The public desktop app of Thunderbird, not a secret of the user. From the official Ortie recipe:
    # https://github.com/pimalaya/ortie/blob/v2.2.0/README.md#google
    client = {"client_id": "406964657835-aq8lmia8j95dhl1a2bvharmfk3t1hgqj.apps.googleusercontent.com",
              "client_secret": "kSmqreRr0qwBWJgbf5Y-PjSU"}
    aliases = LABELS

    def owner(self) -> str:
        return (self.answer(["gmail", "profile", "get", "--json"]) or {}).get("email") or ""

    def search_messages(self, mailbox: str, query: str, limit: int) -> Any:
        label = LABELS.get(mailbox.lower(), mailbox)
        hidden = ["--include-spam-trash"] if label in ("SPAM", "TRASH") else []
        return self.answer(["gmail", "messages", "list", "--label", label, "--max-results", str(limit),
                            "--query", self.native_query(query), "--json", *hidden])

    def find_sent(self, message_id: str, eml: bytes, since: float) -> dict:
        """Gmail gives a sent mail a new Message-ID and Date, so this compares who it is for and what it says."""
        listed = self.answer(["gmail", "messages", "list", "--label", "SENT", "--max-results", str(NEWEST), "--json"]) or {}
        wanted = _content(eml)
        for row in listed.get("ids", []):  # Newest first.
            mail = self.answer(["gmail", "messages", "get", "--format", "minimal", "--json", row["id"]])
            if int(mail["internal-date"]) / 1000 < since - CLOCKS_DIFFER:
                break
            if _content(self.read_raw("sent", row["id"]).encode()) == wanted:
                return {**NO_DRAFT, "found": True}
        return NO_DRAFT

    def upload_draft(self, eml: bytes) -> str:
        return self.new_id(self.tool.run_with_mail([*self.who(), "gmail", "drafts", "create", "--json"], eml))

    def find_draft(self, remote_id: str, message_id: str) -> dict:
        # By id when there is one: listing says for sure that it is gone, a failed get does not.
        query = [] if remote_id else ["--query", f"rfc822msgid:{message_id.strip('<>')}"]
        listed = self.answer(["gmail", "drafts", "list", "--max-results", "500", "--json", *query]) or {}
        rows = [row for row in listed.get("drafts", []) if row["id"] == remote_id or not remote_id]
        if len(rows) == 1:
            return {"found": True, "remote_id": rows[0]["id"], "version": (rows[0].get("message") or {}).get("id", "")}
        if rows or listed.get("next_page"):
            raise CallFailed("Gmail did not give one clear answer about this draft.")
        return NO_DRAFT

    def delete_draft(self, remote_id: str) -> None:
        """Permanent: Gmail does not move drafts to the trash."""
        self.call(["gmail", "drafts", "delete", remote_id])
