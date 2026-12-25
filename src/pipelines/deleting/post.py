"""Asks, or deletes the draft in the mailbox and then marks the local copy. The local copy itself is kept."""
import hashlib
import secrets
from dataclasses import replace

from machine.job import Job
from machine.state import Outcome
from ports.errors import CallFailed, CallTimeout, NotStarted
from ports.write import WritePort
from shared.effects.write_log import write_log


def post(job: Job, draft: dict, write: WritePort) -> tuple[Job, Outcome]:
    step, remote = draft["step"], draft["remote"]
    result = {"draft_id": draft["id"], "subject": draft["subject"], "in_mailbox": remote["found"], "deleted": False}
    if step == "refuse":
        write_log(write, job.run_id, "mail.draft.delete.refused", "blocked", draft_id=draft["id"])
        return replace(job, result={**result, "error": draft["reason"]}, exit_code=1), Outcome.Refused
    if step == "ask":
        token = secrets.token_hex(18)  # Never starts with a dash, which would look like a flag.
        write.drafts.ask_delete(draft["id"], hashlib.sha256(token.encode()).hexdigest())
        write_log(write, job.run_id, "mail.draft.delete.asked", draft_id=draft["id"])
        return replace(job, result={**result, "to": draft["to"], "delete_token": token}), Outcome.Asked
    if step == "delete":
        write.drafts.mark_deleting(draft["id"])
        try:
            if remote["found"]:
                write.mail.delete_draft(job.bindings[0], remote["remote_id"])
        except (NotStarted, CallFailed, CallTimeout) as error:
            write_log(write, job.run_id, "mail.draft.delete", "failure", draft_id=draft["id"], error=str(error))
            advice = "It may still be in the mailbox. Use the same command again to finish."
            return replace(job, result={**result, "deleted": None, "error": f"{error} {advice}"},
                           exit_code=1), Outcome.Refused
        write.drafts.mark_deleted(draft["id"])
    write_log(write, job.run_id, "mail.draft.delete", draft_id=draft["id"])
    return replace(job, result={**result, "in_mailbox": False, "deleted": True}), Outcome.Deleted
