"""Looks at what is installed, set up and signed in. It never opens a mailbox."""
from ports.read import ReadPort


def load_state(asked: dict, read: ReadPort) -> dict:
    accounts = read.accounts.state()
    names = [name for name in accounts["backends"] if name in accounts["signed_up"]]
    return {
        "installed": {"himalaya": read.mail.installed(), "ortie": read.sign_in.installed()},
        "accounts": accounts,
        "bindings": {name: read.mail.bind(name, None, backends) for name, backends in accounts["backends"].items()},
        "tokens": {name: read.credentials.token_state(name) for name in names},
        "credential_store": read.credentials.store_name(),
        "providers": read.mail.describe(),
    }
