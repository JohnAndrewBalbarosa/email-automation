"""Failing: the order of the steps."""
from pipelines.failing import post, pre
from pipelines.failing.build_failure import build_failure


def failing(job, ports):
    pre_out = pre.pre(job)
    build_failure_out = build_failure(pre_out)
    return post.post(job, build_failure_out, ports.write)
