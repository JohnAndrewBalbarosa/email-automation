"""The only place where a mail goes out. It goes out once, and how it ended is written down right after."""
from dataclasses import replace

from machine.job import Job
from machine.state import Outcome
from ports.errors import CallFailed, CallTimeout, NotStarted
from ports.write import WritePort
from shared.effects.save_outcome import save_outcome
from shared.effects.write_log import write_log


def post(job: Job, draft: dict, write: WritePort) -> tuple[Job, Outcome]:
    attempt, binding = job.draft["send"]["id"], job.bindings[0]
    try:
        write.mail.send(binding, draft["eml"])
    except NotStarted as error:
        save_outcome(write, attempt, "not_sent", "not_started")
        write_log(write, job.run_id, "mail.send.not_started", "failure", draft_id=draft["id"], error=str(error))
        return replace(job, result={**job.result, "sent": False, "error": str(error)}, exit_code=1), Outcome.NotSent
    except (CallFailed, CallTimeout) as error:
        ended = "lost" if isinstance(error, CallTimeout) else "failed"
        save_outcome(write, attempt, "unknown", ended)
        write_log(write, job.run_id, "mail.send.unknown", "failure", draft_id=draft["id"], error=str(error))
        return replace(job, draft={**job.draft, "send": {"id": attempt, "error": ended}},
                       result={**job.result, "send_error": str(error)}), Outcome.Unknown
    save_outcome(write, attempt, "sent")
    write_log(write, job.run_id, "mail.send.completed", draft_id=draft["id"], eml_sha256=draft["eml_sha256"])
    result = {**job.result, "sent": True}
    if job.draft["copy"]:
        try:
            write.mail.delete_draft(binding, job.draft["copy"])
        except (NotStarted, CallFailed, CallTimeout) as error:  # The mail is out; a left copy is only untidy.
            result["copy_left_in_drafts"] = str(error)
    return replace(job, result=result), Outcome.Sent
