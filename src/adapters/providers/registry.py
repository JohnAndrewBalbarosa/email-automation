"""The library of vendors behind Receiving. A new vendor is one new file and one line in VENDORS."""
from collections.abc import Callable
from typing import Any

from adapters.providers.gmail import Gmail
from adapters.providers.himalaya import Himalaya
from adapters.providers.outlook import OUTLOOK
from machine.job import Binding
from ports.errors import CallFailed, CallTimeout, NotStarted
from ports.read import ReadFailed

VENDORS = {"gmail": Gmail, **OUTLOOK}
OTHER_NAMES = {"google": "gmail", "microsoft": "outlook", "msgraph": "outlook", "imap": "outlook-imap"}

HOSTS = {name: vendor.host for name, vendor in VENDORS.items()}


class Vendors:
    def __init__(self, tool: Himalaya) -> None:
        self.tool = tool

    def _open(self, binding: Binding):
        return VENDORS[binding.provider](binding.account, self.tool)


class VendorReads(Vendors):
    def bind(self, account: str, requested: str | None, backends: tuple[str, ...]) -> Binding:
        """The settings decide the vendor. The name only counts for an account with no settings yet."""
        wanted = OTHER_NAMES.get(requested or "", requested)
        configured = [name for name, vendor in VENDORS.items() if vendor.backend in backends]
        if wanted and configured and wanted not in configured:
            raise ValueError(f"Account '{account}' is set up as {configured[0]}, not {wanted}.")
        provider = wanted or (configured[0] if configured else OTHER_NAMES.get(account, account))
        if provider not in VENDORS:
            raise ValueError(f"Account '{account}' is not set up; pass --provider {', '.join(VENDORS)}.")
        return Binding(account, provider)

    def installed(self) -> bool:
        return self.tool.installed()

    def describe(self) -> dict:
        return {name: vendor.describe() for name, vendor in VENDORS.items()}

    def _read(self, binding: Binding, action: str, *given) -> Any:
        try:
            return getattr(self._open(binding), action)(*given)
        except (CallFailed, CallTimeout, NotStarted) as error:
            raise ReadFailed(str(error)) from error

    def setup(self, binding: Binding) -> dict:
        return VENDORS[binding.provider].setup()

    def owner(self, binding: Binding) -> str:
        return self._read(binding, "owner")

    def list_messages(self, binding: Binding, mailbox: str, limit: int) -> Any:
        return self._read(binding, "list_messages", mailbox, limit)

    def search_messages(self, binding: Binding, mailbox: str, query: str, limit: int) -> Any:
        return self._read(binding, "search_messages", mailbox, query, limit)

    def read_message(self, binding: Binding, mailbox: str, message_id: str) -> Any:
        return self._read(binding, "read_message", mailbox, message_id)

    def read_raw(self, binding: Binding, mailbox: str, message_id: str) -> str:
        return self._read(binding, "read_raw", mailbox, message_id)

    def find_draft(self, binding: Binding, remote_id: str, message_id: str) -> dict:
        return self._read(binding, "find_draft", remote_id, message_id)

    def find_sent(self, binding: Binding, message_id: str, eml: bytes, since: float) -> dict:
        return self._read(binding, "find_sent", message_id, eml, since)


class VendorWrites(Vendors):
    def download_attachments(self, binding: Binding, mailbox: str, message_id: str,
                             attachment_ids: list[str], folder: str) -> Any:
        return self._open(binding).download_attachments(mailbox, message_id, attachment_ids, folder)

    def send(self, binding: Binding, eml: bytes) -> None:
        self._open(binding).send(eml)

    def upload_draft(self, binding: Binding, eml: bytes) -> str:
        return self._open(binding).upload_draft(eml)

    def delete_draft(self, binding: Binding, remote_id: str) -> None:
        self._open(binding).delete_draft(remote_id)
