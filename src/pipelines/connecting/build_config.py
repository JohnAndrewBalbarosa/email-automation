"""Writes the settings of the new account for both tools. No secret is in them, only the command that gets it."""
import json


def build_config(found: dict) -> dict:
    client, setup, commands, account = found["client"], found["setup"], found["commands"], found["binding"].account
    name, secret = (client.get(key, "") if isinstance(client, dict) else "" for key in ("client_id", "client_secret"))
    if not isinstance(name, str) or not name:
        raise ValueError("A registered OAuth Desktop client file is required (--oauth-client-file).")
    if not isinstance(secret, str):
        raise ValueError("OAuth client_secret must be a string.")
    head, text = f"[accounts.{account}]", json.dumps
    ortie = [head, f"client-id = {text(name)}", f"client-secret.command = {text(commands['client_secret'])}",
             'grant = "authorization-code"', 'pkce = "s256"', "auto-refresh = true",
             *(f"endpoints.{key} = {text(value)}" for key, value in setup["endpoints"].items()),
             'endpoints.redirection = "http://localhost"', f"scopes = {text(list(setup['scopes']))}",
             *(f"extras.{key} = {text(value)}" for key, value in setup["extras"].items()),
             f"storage.read.command = {text(commands['read'])}", f"storage.write.command = {text(commands['write'])}"]
    backend = setup["backend"]
    himalaya = [head, f'{backend}.user-id = "me"', f"{backend}.auth.token.command = {text(commands['token'])}",
                *(f"mailbox.alias.{key} = {text(value)}" for key, value in setup["aliases"].items())]
    return {"client": text({"client_id": name, "client_secret": secret}).encode(),
            "parts": {"ortie": "\n".join(ortie) + "\n", "himalaya": "\n".join(himalaya) + "\n"}}
