"""Answering: the order of the steps."""
from pipelines.answering import post, pre
from pipelines.answering.build_reply import build_reply


def answering(job, ports):
    pre_out = pre.pre(job)
    build_reply_out = build_reply(pre_out)
    return post.post(job, build_reply_out, ports.write)
