"""Puts the draft in the queue and names it in the Job."""
from dataclasses import replace

from machine.job import Job
from machine.state import Outcome
from ports.write import WritePort
from shared.effects.write_log import write_log


def post(job: Job, picked: dict, write: WritePort) -> tuple[Job, Outcome]:
    row, step = picked["row"], picked["step"]
    if step == "Empty":
        return job, Outcome.Empty
    if step == "Next":
        if row["status"] == "draft":
            write.drafts.join_queue(row["id"])
        write_log(write, job.run_id, "mail.send.queued", draft_id=row["id"])
    draft = {"id": row["id"], "message_id": row["message_id"], "send": row["send"], "tried": True}
    result = {"draft_id": row["id"], "eml_sha256": row["eml_sha256"], "sent": False if step == "Next" else None}
    return replace(job, draft=draft, result=result), Outcome.Next if step == "Next" else Outcome.NeedsCheck
