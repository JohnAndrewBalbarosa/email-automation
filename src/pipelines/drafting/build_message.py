"""Makes the mail itself, with its own Message-ID so it can be found again later."""
import mimetypes
from email import policy
from email.message import EmailMessage
from email.utils import format_datetime, localtime, make_msgid, parseaddr


def build_message(mail: dict, files: dict) -> dict:
    sender = parseaddr(mail["from"])[1]
    if "@" not in sender or "\n" in mail["from"] or "\r" in mail["from"]:
        raise ValueError("Invalid email address.")
    message = EmailMessage()
    message["From"] = mail["from"]
    message["To"] = ", ".join(mail["to"])
    if mail["cc"]:
        message["Cc"] = ", ".join(mail["cc"])
    message["Subject"] = mail["subject"]
    message["Date"] = format_datetime(localtime())
    message["Message-ID"] = make_msgid(domain=sender.rsplit("@", 1)[1])
    for name, value in mail["thread"].items():
        if value:
            message[name] = value
    message.set_content(files["body"].decode("utf-8"))
    for name, content in files["attachments"]:
        main, sub = (mimetypes.guess_type(name)[0] or "application/octet-stream").split("/", 1)
        message.add_attachment(content, maintype=main, subtype=sub, filename=name)
    return {"eml": message.as_bytes(policy=policy.SMTP), "message_id": message["Message-ID"],
            "subject": mail["subject"], "recipient_count": len(mail["to"]) + len(mail["cc"]),
            "attachment_count": len(files["attachments"])}
