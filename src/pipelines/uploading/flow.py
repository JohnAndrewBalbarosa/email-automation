"""Uploading: the order of the steps."""
from pipelines.uploading import post, pre
from shared.nodes.load_draft import load_draft
from shared.nodes.check_content import check_content
from shared.nodes.check_recipients import check_recipients


def uploading(job, ports):
    pre_out = pre.pre(job)
    load_draft_out = load_draft(pre_out, ports.read)
    check_content_out = check_content(load_draft_out)
    check_recipients_out = check_recipients(load_draft_out)
    return post.post(job, check_content_out, check_recipients_out, ports.write)
