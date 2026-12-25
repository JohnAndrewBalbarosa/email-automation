"""Downloading: the order of the steps."""
from pipelines.downloading import post, pre
from pipelines.downloading.check_folder import check_folder


def downloading(job, ports):
    pre_out = pre.pre(job)
    check_folder_out = check_folder(pre_out, ports.read)
    return post.post(job, check_folder_out, ports.write)
