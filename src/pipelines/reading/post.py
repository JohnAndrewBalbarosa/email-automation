"""Puts the mail in the Job."""
from dataclasses import replace

from machine.job import Job
from machine.state import Outcome
from ports.write import WritePort
from shared.effects.write_log import write_log


def post(job: Job, answers: list[dict], write: WritePort) -> tuple[Job, Outcome]:
    failed = [answer for answer in answers if "error" in answer]
    write_log(write, job.run_id, "mail.read", "failure" if failed else "success",
              command=job.request["command"], accounts=len(answers), failed=len(failed))
    result = answers[0] if len(answers) == 1 else {"accounts": answers}
    return replace(job, result=result, exit_code=1 if len(failed) == len(answers) else 0), Outcome.Fetched
