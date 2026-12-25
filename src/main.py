"""The state machine and the setup. Loops only here."""
import os
import sys
import uuid
from pathlib import Path

from adapters.accounts.ortie import Ortie
from adapters.accounts.toml_config import TomlConfig
from adapters.console.terminal import Terminal
from adapters.credentials.registry import Credentials
from adapters.providers.himalaya import Himalaya
from adapters.providers.registry import HOSTS, VendorReads, VendorWrites
from adapters.storage.disk import Disk
from adapters.storage.event_log import EventLog
from adapters.storage.mail_store import MailStore
from adapters.storage.sqlite import Sqlite
from machine import pipelines
from machine.job import Job
from machine.state import State
from ports.ports import Ports
from ports.read import ReadPort
from ports.write import WritePort


def build_ports(root: Path) -> Ports:
    disk, tool, base = Disk(root), Himalaya(root), Sqlite(root / ".state" / "mail.db")
    store, accounts, credentials = MailStore(base), TomlConfig(root), Credentials(root)
    sign_in = Ortie(root, Path(__file__).resolve(), HOSTS)
    return Ports(
        read=ReadPort(settings=disk, accounts=accounts, credentials=credentials,
                      sign_in=sign_in, mail=VendorReads(tool), files=disk, drafts=store),
        write=WritePort(log=EventLog(base), mail=VendorWrites(tool),
                        files=disk, screen=Terminal(), drafts=store, accounts=accounts,
                        credentials=credentials, sign_in=sign_in))


def main(argv: list[str]) -> int:
    root = Path(os.environ.get("MAILCTL_ROOT") or Path(__file__).resolve().parents[1])
    ports = build_ports(root)
    job, state = Job(argv=tuple(argv), run_id=str(uuid.uuid4())), State.Receiving
    while state not in (State.Waiting, State.Done):
        job, state = pipelines.run(state, job, ports)
    return job.exit_code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
