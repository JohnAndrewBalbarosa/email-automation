"""What every mailbox can do the same way. A vendor file only holds what is different."""
import json
import re
from typing import Any, Protocol

from ports.errors import CallFailed

NO_DRAFT = {"found": False, "remote_id": "", "version": ""}


class MailTool(Protocol):
    def run(self, args: list[str]) -> str: ...
    def run_with_mail(self, args: list[str], eml: bytes) -> str: ...


class Mailbox:
    backend = ""
    native_api = ""
    mailbox_model = ""
    # For add-account and sign-in. A vendor without endpoints is set up by hand.
    host = ""
    endpoints: dict[str, str] = {}
    scopes: tuple[str, ...] = ()
    extras: dict[str, str] = {}
    client: dict[str, str] = {}
    aliases: dict[str, str] = {}

    def __init__(self, account: str, tool: MailTool) -> None:
        self.account = account
        self.tool = tool

    @classmethod
    def describe(cls) -> dict:
        return {"native_api": cls.native_api, "mailbox_model": cls.mailbox_model}

    @classmethod
    def setup(cls) -> dict:
        return {"backend": cls.backend, "endpoints": cls.endpoints, "scopes": cls.scopes, "extras": cls.extras,
                "client": cls.client, "aliases": cls.aliases}

    def owner(self) -> str:
        """The address of the mailbox, or nothing when this vendor does not tell it."""
        return ""

    def call(self, args: list[str]) -> str:
        return self.tool.run([*self.who(), *args])

    def who(self) -> list[str]:
        return ["--account", self.account, "--backend", self.backend]

    def answer(self, args: list[str]) -> Any:
        return self.parse(self.call(args))

    @staticmethod
    def parse(raw: str) -> Any:
        try:
            return json.loads(raw) if raw.strip() else None
        except json.JSONDecodeError as error:
            raise CallFailed("The mail program gave an answer that is not JSON.") from error

    def list_messages(self, mailbox: str, limit: int) -> Any:
        return self.answer(["envelope", "list", "--mailbox", mailbox, "--page-size", str(limit), "--json"])

    def search_messages(self, mailbox: str, query: str, limit: int) -> Any:
        return self.answer(["envelope", "search", "--mailbox", mailbox, "--page-size", str(limit), "--json", query])

    def read_message(self, mailbox: str, message_id: str) -> Any:
        return self.answer(["message", "read", "--mailbox", mailbox, "--json", message_id])

    def read_raw(self, mailbox: str, message_id: str) -> str:
        return self.call(["message", "read", "--mailbox", mailbox, "--raw", message_id])

    def send(self, eml: bytes) -> None:
        self.tool.run_with_mail([*self.who(), "message", "send"], eml)

    def find_sent(self, message_id: str, eml: bytes, since: float) -> dict:
        """Looks only in the sent mail. Not finding it is no proof that it was not sent."""
        raise NotImplementedError

    # Drafts. There is no general delete here on purpose: nothing but a draft can be removed.
    def upload_draft(self, eml: bytes) -> str:
        """Returns the id of the new draft, or nothing when the tool does not tell it."""
        raise NotImplementedError

    def find_draft(self, remote_id: str, message_id: str) -> dict:
        """Looks only in the drafts of this mailbox. Raises CallFailed when it cannot be sure."""
        raise NotImplementedError

    def delete_draft(self, remote_id: str) -> None:
        raise NotImplementedError

    @staticmethod
    def new_id(raw: str) -> str:
        """Some versions answer with an id, others with a sentence that has the id in backticks."""
        try:
            answer = json.loads(raw)
        except ValueError:
            answer = raw
        if isinstance(answer, dict) and isinstance(answer.get("id"), str):
            return answer["id"]
        named = re.search(r"draft[^`]*`([^`]+)`", json.dumps(answer), flags=re.IGNORECASE)
        return named[1] if named else ""

    def download_attachments(self, mailbox: str, message_id: str, attachment_ids: list[str], folder: str) -> Any:
        raw = self.call(["attachment", "download", "--mailbox", mailbox, "--dir", folder, message_id, *attachment_ids])
        try:
            return json.loads(raw) if raw.strip() else None
        except json.JSONDecodeError:
            return {"result": raw.strip()}  # This command answers in plain text on some versions.

    @staticmethod
    def native_query(query: str) -> str:
        """`subject hello` becomes `subject:hello`; anything else is already the vendor's own syntax."""
        simple = re.fullmatch(r"(subject|from|to)\s+(.+)", query.strip(), flags=re.IGNORECASE)
        return f"{simple[1].lower()}:{simple[2]}" if simple else query
