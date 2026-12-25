"""Reads the app that asks for access, and how its vendor wants the sign-in."""
import json

from ports.read import ReadPort


def load_client(asked: dict, read: ReadPort) -> dict:
    there = read.accounts.state()
    if there["errors"]:
        raise ValueError("The settings cannot be read, so nothing is added: " + ", ".join(there["errors"]))
    if asked["binding"].account in {*there["backends"], *there["signed_up"]}:
        raise ValueError("Account already exists; use sign-in to connect it again.")
    setup = read.mail.setup(asked["binding"])
    if not setup["endpoints"]:
        raise ValueError(f"{asked['binding'].provider} accounts are set up by hand; see the README.")
    client = setup["client"]
    if asked["client_file"]:
        file = read.files.load(asked["client_file"], 65536)
        if file["too_big"]:
            raise ValueError("OAuth client metadata exceeds the input limit.")
        document = json.loads(file["content"].decode("utf-8-sig"))
        client = document.get("installed", document) if isinstance(document, dict) else {}
    return {**asked, "setup": setup, "client": client, "commands": read.sign_in.commands(asked["binding"].account)}
