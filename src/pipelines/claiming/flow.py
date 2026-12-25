"""Claiming: the order of the steps."""
from pipelines.claiming import post, pre
from shared.nodes.load_draft import load_draft
from pipelines.claiming.check_token import check_token
from shared.nodes.check_content import check_content
from shared.nodes.find_remote import find_remote


def claiming(job, ports):
    pre_out = pre.pre(job)
    load_draft_out = load_draft(pre_out, ports.read)
    check_token_out = check_token(load_draft_out)
    check_content_out = check_content(load_draft_out)
    find_remote_out = find_remote(load_draft_out, ports.read)
    return post.post(job, check_token_out, check_content_out, find_remote_out, ports.write)
