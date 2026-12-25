"""Writes down what the sent mail shows. Nothing is sent from here."""
from dataclasses import replace

from machine.job import Job
from machine.state import Outcome
from ports.write import WritePort
from shared.effects.save_outcome import save_outcome
from shared.effects.write_log import write_log

ANSWERS = {
    "sent": (True, ""),
    "not_sent": (False, "It was not sent. The draft is safe; use the same command to try again."),
    "unknown": (None, "It is not known if it was sent, so it is locked and will not be sent again. "
                      "Look in the sent mail, and make a new draft if it is not there."),
}


def post(job: Job, seen: dict, write: WritePort) -> tuple[Job, Outcome]:
    verdict = seen["verdict"]
    save_outcome(write, seen["send"]["id"], verdict, seen["ended"])
    write_log(write, job.run_id, "mail.send.reconciled", "success" if verdict == "sent" else "failure",
              draft_id=job.draft["id"], verdict=verdict)
    sent, advice = ANSWERS[verdict]
    result = {**job.result, "sent": sent, **({"error": advice} if advice else {})}
    return replace(job, result=result, exit_code=0 if sent else 1), Outcome.Settled
