"""Opens the sign-in page and waits. Ortie saves the token itself."""
from dataclasses import replace

from machine.job import Job
from ports.write import WritePort
from shared.effects.write_log import write_log


def run_sign_in(job: Job, profile: str | None, write: WritePort) -> Job:
    binding = job.bindings[0]
    write.sign_in.sign_in(binding, profile)
    write_log(write, job.run_id, "mail.account.signed_in", provider=binding.provider)
    return replace(job, result={"account": binding.account, "provider": binding.provider, "sent": False, **job.result})
