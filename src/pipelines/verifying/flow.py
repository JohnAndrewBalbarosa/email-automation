"""Verifying: the order of the steps."""
from pipelines.verifying import post, pre
from shared.nodes.find_remote import find_remote
from shared.nodes.decide_outcome import decide_outcome


def verifying(job, ports):
    pre_out = pre.pre(job)
    find_remote_out = find_remote(pre_out, ports.read)
    decide_outcome_out = decide_outcome(find_remote_out)
    return post.post(job, decide_outcome_out, ports.write)
