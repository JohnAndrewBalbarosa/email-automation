"""Takes the mail and a place in the rate limit in one step, before anything goes out."""
from dataclasses import replace

from machine.job import Job
from machine.state import Outcome
from ports.write import WritePort
from shared.effects.write_log import write_log

WINDOW = 600  # Seconds, as in the name of the policy: max_sends_per_10_minutes.


def post(job: Job, token_fits: bool, draft: dict, looked: dict, write: WritePort) -> tuple[Job, Outcome]:
    reason = _refusal(token_fits, draft, looked["remote"])
    if reason:
        write.drafts.leave_queue(draft["id"])
        write_log(write, job.run_id, "mail.send.refused", "blocked", draft_id=draft["id"], reason=reason)
        return replace(job, result={**job.result, "error": reason}, exit_code=1), Outcome.Refused
    attempt = write.drafts.claim_send(draft["id"], int(job.policy["max_sends_per_10_minutes"]), WINDOW)
    if attempt is None:
        write_log(write, job.run_id, "mail.send.rate_full", "blocked", draft_id=draft["id"])
        reason = "Send rate exceeds policy. The draft stays in the queue; use the same command again later."
        return replace(job, draft={**job.draft, "still_queued": True}, result={**job.result, "error": reason},
                       exit_code=1), Outcome.RateFull
    write_log(write, job.run_id, "mail.send.claimed", draft_id=draft["id"], eml_sha256=draft["eml_sha256"])
    # From here on "not known" is the honest answer until Sending says otherwise.
    return replace(job, draft={**job.draft, "send": {"id": attempt, "error": ""},
                               "copy": looked["remote"]["remote_id"]}, result={**job.result, "sent": None}), Outcome.Claimed


def _refusal(token_fits: bool, draft: dict, remote: dict) -> str:
    if not token_fits:
        return "Confirmation token does not match this draft."
    if not draft["upload"]:
        return ""
    if draft["upload"]["outcome"] != "sent":
        return "Its upload is not settled yet. Use upload-draft first."
    if not remote["found"]:
        return "Its copy is no longer in the drafts of the mailbox. It may have been sent or deleted there."
    if remote["version"] != draft["remote_version"]:
        return "Its copy was changed in the mailbox, so the approved text is old. Send it from there or make a new draft."
    return ""
