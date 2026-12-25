"""Drafting: the order of the steps."""
from pipelines.drafting import post, pre
from pipelines.drafting.load_original import load_original
from pipelines.drafting.load_files import load_files
from pipelines.drafting.pick_recipients import pick_recipients
from pipelines.drafting.check_files import check_files
from shared.nodes.check_recipients import check_recipients
from pipelines.drafting.build_message import build_message


def drafting(job, ports):
    pre_out = pre.pre(job)
    load_original_out = load_original(pre_out, ports.read)
    load_files_out = load_files(pre_out, ports.read)
    pick_recipients_out = pick_recipients(load_original_out)
    check_files_out = check_files(load_files_out)
    check_recipients_out = check_recipients(pick_recipients_out)
    build_message_out = build_message(check_recipients_out, check_files_out)
    return post.post(job, build_message_out, ports.write)
