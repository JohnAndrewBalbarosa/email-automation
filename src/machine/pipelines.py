"""Which pipeline runs in which state. State, folder and function have one name. Nothing else knows the pipelines."""
from dataclasses import replace

from machine import gate
from machine.job import Job
from machine.state import Outcome, State
from pipelines.answering.flow import answering
from pipelines.checking_status.flow import checking_status
from pipelines.claiming.flow import claiming
from pipelines.connecting.flow import connecting
from pipelines.deleting.flow import deleting
from pipelines.downloading.flow import downloading
from pipelines.drafting.flow import drafting
from pipelines.failing.flow import failing
from pipelines.identifying.flow import identifying
from pipelines.queueing.flow import queueing
from pipelines.reading.flow import reading
from pipelines.receiving.flow import receiving
from pipelines.reconciling.flow import reconciling
from pipelines.sending.flow import sending
from pipelines.serving_token.flow import serving_token
from pipelines.signing_in.flow import signing_in
from pipelines.uploading.flow import uploading
from pipelines.verifying.flow import verifying
from ports.ports import Ports

PIPELINES = {
    State.Receiving: receiving,
    State.Reading: reading,
    State.Downloading: downloading,
    State.CheckingStatus: checking_status,
    State.Drafting: drafting,
    State.Uploading: uploading,
    State.Verifying: verifying,
    State.Deleting: deleting,
    State.Queueing: queueing,
    State.Claiming: claiming,
    State.Sending: sending,
    State.Reconciling: reconciling,
    State.Connecting: connecting,
    State.SigningIn: signing_in,
    State.Identifying: identifying,
    State.ServingToken: serving_token,
    State.Failing: failing,
    State.Answering: answering,
}


def run(state: State, job: Job, ports: Ports) -> tuple[Job, State]:
    """One state: its pipeline ends in post, and the outcome of post leads straight to the next state."""
    try:
        job, outcome = PIPELINES[state](job, ports)
    except Exception as error:
        job, outcome = replace(job, error=job.error or str(error) or type(error).__name__, exit_code=1), Outcome.Failed
    if outcome is Outcome.Failed:
        job = replace(job, failed_at=job.failed_at or state.name)
    return job, gate.next_state(state, outcome)
