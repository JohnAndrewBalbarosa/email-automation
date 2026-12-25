"""Uploads a draft that was saved earlier. A try that is not settled is only looked up."""
from dataclasses import replace

from machine.job import Job
from machine.state import Outcome
from ports.write import WritePort
from shared.effects.save_copy import save_copy


def post(job: Job, draft: dict, checked: dict, write: WritePort) -> tuple[Job, Outcome]:
    if draft["status"] != "draft":
        raise ValueError(f"This draft is {draft['status']}, so it is not uploaded.")
    job = replace(job, result={"draft_id": draft["id"], "subject": draft["subject"], "uploaded": False, "sent": False})
    if draft["upload"]:
        # A crash leaves no error behind, so it counts as a lost answer.
        tried = {**draft["upload"], "error": draft["upload"]["error"] or "timeout"}
        return replace(job, draft={"id": draft["id"], "message_id": draft["message_id"],
                                   "remote_draft_id": draft["remote_draft_id"], "upload": tried}), Outcome.Uploaded
    return save_copy(job, draft, write)
