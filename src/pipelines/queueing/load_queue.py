"""Reads where the draft stands now. Only a draft of the bound account counts."""
from ports.read import ReadPort


def load_queue(asked: dict, read: ReadPort) -> dict:
    draft = read.drafts.draft(asked["draft_id"])
    if draft["account"] != asked["binding"].account:
        raise ValueError("This draft belongs to another account.")
    return {**asked, "row": draft}
