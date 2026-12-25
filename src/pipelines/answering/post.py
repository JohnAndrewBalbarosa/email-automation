"""Shows the answer and closes the log of this run."""
from machine.job import Job
from machine.state import Outcome
from ports.write import WritePort
from shared.effects.write_log import write_log


def post(job: Job, reply: dict, write: WritePort) -> tuple[Job, Outcome]:
    if job.error:
        write_log(write, job.run_id, "mail.command.failed", "failure", error=job.error)
    else:
        write_log(write, job.run_id, "mail.command.completed")
    if job.argv[:1] == ("token",):  # The program that called takes normal output for the token itself.
        write.screen.warn(reply["error"])
    else:
        write.screen.show(reply)
    return job, Outcome.StillQueued if job.draft.get("still_queued") else Outcome.Answered
