"""Saves the draft on this computer, then puts a copy in the mailbox, unless the user wants it only here."""
import hashlib
import secrets
import uuid
from dataclasses import replace

from machine.job import Job
from machine.state import Outcome
from ports.write import WritePort
from shared.effects.save_copy import save_copy
from shared.effects.write_log import write_log


def post(job: Job, built: dict, write: WritePort) -> tuple[Job, Outcome]:
    token = secrets.token_hex(18)  # Never starts with a dash, which would look like a flag.
    draft = {"id": str(uuid.uuid4()), "message_id": built["message_id"], "eml": built["eml"],
             "eml_sha256": hashlib.sha256(built["eml"]).hexdigest(),
             "token_hash": hashlib.sha256(token.encode()).hexdigest()}
    write.drafts.save_draft(draft, job.bindings[0])
    counts = {key: built[key] for key in ("recipient_count", "attachment_count")}
    write_log(write, job.run_id, "mail.draft.created", draft_id=draft["id"], **counts)
    result = {"draft_id": draft["id"], "confirmation_token": token, "subject": built["subject"], **counts,
              "eml_sha256": draft["eml_sha256"], "uploaded": False, "sent": False}
    job = replace(job, draft={"id": draft["id"]}, result=result)
    if job.request["local_only"]:
        return job, Outcome.LocalOnly
    try:
        return save_copy(job, draft, write)
    except Exception as error:  # The draft is saved, so the answer must still name it. The copy may be there or not.
        return replace(job, result={**result, "uploaded": None}, error=str(error) or type(error).__name__, exit_code=1), Outcome.Failed
