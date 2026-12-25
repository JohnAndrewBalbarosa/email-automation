"""ServingToken: the order of the steps."""
from pipelines.serving_token import post, pre
from pipelines.serving_token.load_secret import load_secret


def serving_token(job, ports):
    pre_out = pre.pre(job)
    load_secret_out = load_secret(pre_out, ports.read)
    return post.post(job, load_secret_out, ports.write)
