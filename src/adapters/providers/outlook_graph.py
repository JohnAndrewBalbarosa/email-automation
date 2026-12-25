"""Outlook, over Microsoft Graph."""
import hashlib
import json
from typing import Any

from adapters.providers.base import NO_DRAFT, Mailbox
from ports.errors import CallFailed

# What a person can change in a draft. Graph shows no version here, so these stand in for one.
CONTENT = ("subject", "body", "toRecipients", "ccRecipients", "bccRecipients", "hasAttachments")


class OutlookGraph(Mailbox):
    backend = "msgraph"
    native_api = "Microsoft Graph v1.0"
    mailbox_model = "mailFolders"
    host = "login.microsoftonline.com"
    endpoints = {"authorization": "https://login.microsoftonline.com/common/oauth2/v2.0/authorize",
                 "token": "https://login.microsoftonline.com/common/oauth2/v2.0/token"}
    scopes = ("https://graph.microsoft.com/User.Read", "https://graph.microsoft.com/Mail.ReadWrite",
              "https://graph.microsoft.com/Mail.Send", "offline_access")

    def owner(self) -> str:
        me = self.answer(["msgraph", "profile", "get", "--json"]) or {}
        return me.get("mail") or me.get("user-principal-name") or ""

    def search_messages(self, mailbox: str, query: str, limit: int) -> Any:
        return self.answer(["msgraph", "message", "list", "--folder", mailbox, "--top", str(limit),
                            "--search", self.native_query(query), "--json"])

    def find_sent(self, message_id: str, eml: bytes, since: float) -> dict:
        listed = self.answer(["msgraph", "message", "list", "--folder", "sentitems", "--top", "100",
                              "--select", "id,internetMessageId", "--json"]) or {}
        return {**NO_DRAFT, "found": any(row.get("internetMessageId") == message_id
                                         for row in listed.get("messages", []))}

    def _version(self, remote_id: str) -> str:
        mail = self.answer(["msgraph", "message", "get", remote_id, "--json"]) or {}
        return hashlib.sha256(json.dumps([mail.get(name) for name in CONTENT], sort_keys=True).encode()).hexdigest()

    def upload_draft(self, eml: bytes) -> str:
        return self.new_id(self.tool.run_with_mail(
            [*self.who(), "msgraph", "message", "create", "--folder", "drafts", "--json"], eml))

    def find_draft(self, remote_id: str, message_id: str) -> dict:
        listed = self.answer(["msgraph", "message", "list", "--folder", "drafts", "--top", "500",
                              "--select", "id,isDraft,internetMessageId", "--json"]) or {}
        rows = [row for row in listed.get("messages", []) if row.get("isDraft") is True and
                (row["id"] == remote_id if remote_id else row.get("internetMessageId") == message_id)]
        if len(rows) == 1:
            return {"found": True, "remote_id": rows[0]["id"], "version": self._version(rows[0]["id"])}
        if rows or listed.get("next_page"):
            raise CallFailed("Outlook did not give one clear answer about this draft.")
        return NO_DRAFT

    def delete_draft(self, remote_id: str) -> None:
        """Graph deletes any mail with this call, so it is looked up in the drafts one more time first."""
        if self.find_draft(remote_id, "")["found"]:
            self.call(["msgraph", "message", "delete", remote_id])
