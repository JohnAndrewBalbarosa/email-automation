"""For a reply: the mail that is answered."""
from email import policy
from email.parser import BytesParser

from ports.read import ReadPort

HEADERS = ("From", "Reply-To", "Subject", "Message-ID", "References")


def load_original(asked: dict, read: ReadPort) -> dict:
    request, headers = asked["request"], {}
    if request["command"] == "reply-draft":
        raw = read.mail.read_raw(asked["binding"], request["mailbox"], request["message_id"])
        mail = BytesParser(policy=policy.default).parsebytes(raw.encode())
        headers = {name: str(mail.get(name, "")) for name in HEADERS}
    return {**asked, "original": headers}
