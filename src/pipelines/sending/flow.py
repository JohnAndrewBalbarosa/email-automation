"""Sending: the order of the steps."""
from pipelines.sending import post, pre
from shared.nodes.load_draft import load_draft


def sending(job, ports):
    pre_out = pre.pre(job)
    load_draft_out = load_draft(pre_out, ports.read)
    return post.post(job, load_draft_out, ports.write)
