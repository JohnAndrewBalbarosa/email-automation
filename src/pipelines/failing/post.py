"""The one place for failures on their way to the answer."""
from dataclasses import replace

from machine.job import Job
from machine.state import Outcome
from ports.write import WritePort
from shared.effects.write_log import write_log


def post(job: Job, failure: dict, write: WritePort) -> tuple[Job, Outcome]:
    write_log(write, job.run_id, "mail.state.failed", "failure", state=job.failed_at)
    return replace(job, result=failure), Outcome.Handled
