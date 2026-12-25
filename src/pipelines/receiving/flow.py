"""Receiving: the order of the steps."""
from pipelines.receiving import post, pre
from pipelines.receiving.parse_args import parse_args
from pipelines.receiving.load_policy import load_policy
from pipelines.receiving.bind_account import bind_account
from pipelines.receiving.pick_route import pick_route


def receiving(job, ports):
    pre_out = pre.pre(job)
    parse_args_out = parse_args(pre_out)
    load_policy_out = load_policy(pre_out, ports.read)
    bind_account_out = bind_account(parse_args_out, ports.read)
    pick_route_out = pick_route(bind_account_out, load_policy_out)
    return post.post(job, pick_route_out, ports.write)
