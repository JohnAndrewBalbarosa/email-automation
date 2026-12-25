"""Gets the secret from the store, or from the program that calls when it wants to save one."""
import json

from ports.read import ReadPort


def load_secret(asked: dict, read: ReadPort) -> dict:
    try:
        if asked["operation"] == "write":
            return {**asked, "payload": read.credentials.incoming(), "failed": ""}
        if asked["operation"] == "delete":
            return {**asked, "payload": b"", "failed": ""}
        payload = read.credentials.secret(asked["account"], asked["kind"])
        if asked["operation"] == "client-secret":
            payload = json.loads(payload)["client_secret"].encode()
        return {**asked, "payload": payload, "failed": ""}
    except (OSError, ValueError, TypeError, KeyError) as error:
        return {**asked, "payload": b"", "failed": type(error).__name__}
