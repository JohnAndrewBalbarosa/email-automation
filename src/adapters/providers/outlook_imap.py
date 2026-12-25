"""Outlook, over IMAP and SMTP: for schools and companies that do not allow Graph."""
from adapters.providers.base import NO_DRAFT, Mailbox
from ports.errors import CallFailed

DRAFTS = "Drafts"
SENT = "Sent Items"
NEWEST = 500


class OutlookImap(Mailbox):
    backend = "imap"
    native_api = "IMAP4rev1 + SMTP (XOAUTH2)"
    mailbox_model = "imapFolders"
    host = "login.microsoftonline.com"

    def upload_draft(self, eml: bytes) -> str:
        self.tool.run_with_mail([*self.who(), "imap", "append", DRAFTS, "--flag", "\\Draft", "--json"], eml)
        return ""  # APPEND names no id here, so Verifying looks it up by Message-ID.

    def send(self, eml: bytes) -> None:
        self.tool.run_with_mail(["--account", self.account, "--backend", "smtp", "message", "send"], eml)

    def find_sent(self, message_id: str, eml: bytes, since: float) -> dict:
        return {**NO_DRAFT, "found": bool(self._same(SENT, message_id))}

    def find_draft(self, remote_id: str, message_id: str) -> dict:
        same = self._same(DRAFTS, message_id)
        if len(same) > 1:
            raise CallFailed("More than one draft has this Message-ID.")
        if not same:
            return NO_DRAFT
        number = str(same[0]["uid"])  # A changed draft gets a new number or another size.
        return {"found": True, "remote_id": number, "version": f"{number}:{same[0].get('size')}"}

    def _same(self, mailbox: str, message_id: str) -> list[dict]:
        numbers = [str(row["id"]) for row in
                   (self.answer(["imap", "search", "--mailbox", mailbox, "--undeleted", "--json"]) or {}).get("ids", [])][-NEWEST:]
        if not numbers:
            return []
        rows = self.answer(["imap", "fetch", "--mailbox", mailbox, "--envelope", "--size", "--json", ",".join(numbers)])
        return [row for row in rows["messages"]
                if ((row.get("envelope") or {}).get("message_id") or "").strip("<> ") == message_id.strip("<> ")]

    def delete_draft(self, remote_id: str) -> None:
        """Moves it to the trash. A plain IMAP expunge would also remove other mail marked as deleted."""
        self.call(["message", "delete", "--mailbox", DRAFTS, remote_id])
