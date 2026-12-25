"""Puts the status in the Job."""
from dataclasses import replace

from machine.job import Job
from machine.state import Outcome
from ports.write import WritePort
from shared.effects.write_log import write_log


def post(job: Job, status: dict, write: WritePort) -> tuple[Job, Outcome]:
    write_log(write, job.run_id, "mail.status.checked", **status["installed"])
    return replace(job, result=status), Outcome.Checked
