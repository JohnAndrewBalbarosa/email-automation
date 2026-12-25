"""Deleting: the order of the steps."""
from pipelines.deleting import post, pre
from shared.nodes.load_draft import load_draft
from shared.nodes.find_remote import find_remote
from pipelines.deleting.check_deletable import check_deletable


def deleting(job, ports):
    pre_out = pre.pre(job)
    load_draft_out = load_draft(pre_out, ports.read)
    find_remote_out = find_remote(load_draft_out, ports.read)
    check_deletable_out = check_deletable(find_remote_out)
    return post.post(job, check_deletable_out, ports.write)
