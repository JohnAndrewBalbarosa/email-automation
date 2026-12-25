"""Puts a draft in the drafts of the mailbox, once, and writes down how that ended."""
import time
from dataclasses import replace

from machine.job import Job
from machine.state import Outcome
from ports.errors import CallFailed, CallTimeout, NotStarted
from ports.write import WritePort
from shared.effects.save_outcome import save_outcome
from shared.effects.write_log import write_log


def save_copy(job: Job, draft: dict, write: WritePort) -> tuple[Job, Outcome]:
    known = {"id": draft["id"], "message_id": draft["message_id"]}
    attempt, started = write.drafts.start_attempt(draft["id"], "upload"), time.time()
    remote_id, ended, outcome, reason = "", "", Outcome.Uploaded, ""
    try:
        remote_id = write.mail.upload_draft(job.bindings[0], draft["eml"])
    except NotStarted as error:
        outcome, ended, reason = Outcome.NotUploaded, "not_started", str(error)
    except (CallFailed, CallTimeout) as error:
        ended, reason = "timeout" if isinstance(error, CallTimeout) else "failed", str(error)
        outcome = Outcome.Unknown
    save_outcome(write, attempt, "not_sent" if outcome is Outcome.NotUploaded else "unknown", ended or "timeout",
                 {"remote_id": remote_id, "version": ""} if remote_id else None)
    write_log(write, job.run_id, "mail.draft.upload", "failure" if reason else "success", draft_id=draft["id"],
              error=reason)
    # Until Verifying has looked, the honest answer is "not known", never "no".
    result = {**job.result, "uploaded": False if outcome is Outcome.NotUploaded else None}
    if reason:
        result["upload_error"] = reason
    tried = {"id": attempt, "error": ended or "timeout", "started_at": started}
    job = replace(job, draft={**known, "remote_draft_id": remote_id, "upload": tried}, result=result)
    return replace(job, exit_code=1) if outcome is Outcome.NotUploaded else job, outcome
