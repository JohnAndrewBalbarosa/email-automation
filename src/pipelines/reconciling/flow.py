"""Reconciling: the order of the steps."""
from pipelines.reconciling import post, pre
from pipelines.reconciling.find_sent import find_sent
from shared.nodes.load_draft import load_draft
from shared.nodes.decide_outcome import decide_outcome


def reconciling(job, ports):
    pre_out = pre.pre(job)
    load_draft_out = load_draft(pre_out, ports.read)
    find_sent_out = find_sent(pre_out, load_draft_out, ports.read)
    decide_outcome_out = decide_outcome(find_sent_out)
    return post.post(job, decide_outcome_out, ports.write)
