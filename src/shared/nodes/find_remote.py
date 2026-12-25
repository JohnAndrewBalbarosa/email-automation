"""Looks for the mail in the drafts of the mailbox. A draft that was never uploaded is not asked for."""
from ports.read import ReadPort


def find_remote(draft: dict, read: ReadPort) -> dict:
    remote = {"found": False, "remote_id": "", "version": ""}
    if draft["remote_draft_id"] or draft["upload"]:
        remote = read.mail.find_draft(draft["binding"], draft["remote_draft_id"], draft["message_id"])
    return {**draft, "remote": remote}
