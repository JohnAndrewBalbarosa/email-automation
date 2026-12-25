"""Attachments may only be saved inside the allowed folders."""
from pathlib import Path

from ports.read import ReadPort


def check_folder(asked: dict, read: ReadPort) -> str:
    folder = Path(read.settings.resolve(asked["folder"]))
    roots = [Path(read.settings.resolve(root)) for root in asked["allowed"]]
    if not any(folder == root or root in folder.parents for root in roots):
        raise ValueError("Download destination is outside the allowed attachment roots.")
    return str(folder)
