"""Queueing: the order of the steps."""
from pipelines.queueing import post, pre
from pipelines.queueing.load_queue import load_queue
from pipelines.queueing.pick_next import pick_next


def queueing(job, ports):
    pre_out = pre.pre(job)
    load_queue_out = load_queue(pre_out, ports.read)
    pick_next_out = pick_next(load_queue_out)
    return post.post(job, pick_next_out, ports.write)
