"""Writes down if the draft is really in the mailbox."""
from dataclasses import replace

from machine.job import Job
from machine.state import Outcome
from ports.write import WritePort
from shared.effects.save_outcome import save_outcome
from shared.effects.write_log import write_log

ADVICE = {
    "not_sent": "The draft is not in the mailbox. The local draft is safe; use upload-draft to try again.",
    "unknown": "It is not known if the draft arrived. The local draft is safe; use upload-draft in 10 minutes to "
               "look again. It will not be uploaded twice.",
}


def post(job: Job, seen: dict, write: WritePort) -> tuple[Job, Outcome]:
    verdict, upload = seen["verdict"], seen["upload"]
    save_outcome(write, upload["id"], verdict, seen["ended"], seen["remote"] if verdict == "sent" else None)
    write_log(write, job.run_id, "mail.draft.verified", "success" if verdict == "sent" else "failure",
              draft_id=job.draft["id"], verdict=verdict)
    if verdict == "sent":
        kept = {key: value for key, value in job.result.items() if key != "upload_error"}
        result = {**kept, "uploaded": True, "remote_draft_id": seen["remote"]["remote_id"]}
        return replace(job, result=result), Outcome.Verified
    return replace(job, result={**job.result, "uploaded": None if verdict == "unknown" else False,
                                "upload_advice": ADVICE[verdict]}, exit_code=1), Outcome.NotThere
