"""Saves the client in the credential store, then the settings, and signs in. When the settings fail, the client goes too."""
from dataclasses import replace

from machine.job import Job
from machine.state import Outcome
from ports.write import WritePort
from shared.effects.run_sign_in import run_sign_in
from shared.effects.write_log import write_log


def post(job: Job, built: dict, write: WritePort) -> tuple[Job, Outcome]:
    binding = job.bindings[0]
    write.credentials.write(binding.account, "client", built["client"])
    try:
        write.accounts.add(binding.account, built["parts"])
    except (OSError, ValueError):
        write.credentials.delete(binding.account, "client")
        raise
    write_log(write, job.run_id, "mail.account.configured", provider=binding.provider)
    job = replace(job, result={"account": binding.account, "provider": binding.provider, "configured": True, "authorized": False,
                              "sent": False})
    if job.request["configure_only"]:
        return job, Outcome.ConfigOnly
    try:
        return run_sign_in(job, job.request["browser_profile"], write), Outcome.SignedIn
    except Exception as error:  # The settings are saved, so the answer must still say that.
        return replace(job, error=str(error) or type(error).__name__, exit_code=1), Outcome.Failed
