"""Reads the text and the attachments the user named."""
from ports.read import ReadPort


def load_files(asked: dict, read: ReadPort) -> dict:
    request, policy = asked["request"], asked["policy"]
    return {
        "body": read.files.load(request["body_file"], int(policy["max_body_bytes"])),
        "attachments": [read.files.load(path, int(policy["max_attachment_bytes"])) for path in request["attach"]],
        "project": read.settings.resolve("."),
        "private": [read.settings.resolve(".tools"), read.settings.resolve(".state")],
        "allowed": [read.settings.resolve(root) for root in policy["allowed_attachment_roots"]],
        "policy": policy,
    }
