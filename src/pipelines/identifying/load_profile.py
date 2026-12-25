"""Asks the mailbox whose it is, and which mailboxes the other accounts have."""
from ports.read import ReadPort


def load_profile(asked: dict, read: ReadPort) -> dict:
    if read.credentials.token_state(asked["binding"].account) != "stored":
        raise ValueError("The sign-in did not store an access token.")
    return {**asked, "address": read.mail.owner(asked["binding"]), "owners": read.drafts.owners()}
