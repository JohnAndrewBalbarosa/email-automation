"""Looks for the mail in the sent mail, from the moment the send began."""
from ports.read import ReadPort


def find_sent(asked: dict, draft: dict, read: ReadPort) -> dict:
    remote = read.mail.find_sent(asked["binding"], draft["message_id"], draft["eml"], draft["send"]["started_at"])
    return {**asked, "remote": remote}
