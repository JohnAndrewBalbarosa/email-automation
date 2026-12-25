"""SigningIn: the order of the steps."""
from pipelines.signing_in import post, pre


def signing_in(job, ports):
    pre_out = pre.pre(job)
    return post.post(job, pre_out, ports.write)
