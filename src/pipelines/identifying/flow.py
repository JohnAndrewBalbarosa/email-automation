"""Identifying: the order of the steps."""
from pipelines.identifying import post, pre
from pipelines.identifying.load_profile import load_profile
from pipelines.identifying.match_owner import match_owner


def identifying(job, ports):
    pre_out = pre.pre(job)
    load_profile_out = load_profile(pre_out, ports.read)
    match_owner_out = match_owner(load_profile_out)
    return post.post(job, match_owner_out, ports.write)
