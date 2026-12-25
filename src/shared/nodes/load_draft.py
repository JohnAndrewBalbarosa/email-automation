"""Reads one saved draft and who it is for."""
from email import policy
from email.parser import BytesParser
from email.utils import getaddresses

from ports.read import ReadPort


def load_draft(asked: dict, read: ReadPort) -> dict:
    draft = read.drafts.draft(asked["draft_id"])
    mail = BytesParser(policy=policy.default).parsebytes(draft["eml"])

    def people(name: str) -> list[str]:
        return [address for _, address in getaddresses([str(mail.get(name, ""))]) if address]

    return {**asked, **draft, "to": people("To"), "cc": people("Cc"), "subject": str(mail["Subject"])}
