"""Connects an account that is already set up."""
from machine.job import Job
from machine.state import Outcome
from ports.write import WritePort
from shared.effects.run_sign_in import run_sign_in


def post(job: Job, profile: str | None, write: WritePort) -> tuple[Job, Outcome]:
    return run_sign_in(job, profile, write), Outcome.SignedIn
