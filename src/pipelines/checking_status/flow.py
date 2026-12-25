"""CheckingStatus: the order of the steps."""
from pipelines.checking_status import post, pre
from pipelines.checking_status.load_state import load_state
from pipelines.checking_status.build_status import build_status


def checking_status(job, ports):
    pre_out = pre.pre(job)
    load_state_out = load_state(pre_out, ports.read)
    build_status_out = build_status(load_state_out)
    return post.post(job, build_status_out, ports.write)
