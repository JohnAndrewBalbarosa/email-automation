"""Connecting: the order of the steps."""
from pipelines.connecting import post, pre
from pipelines.connecting.load_client import load_client
from pipelines.connecting.build_config import build_config


def connecting(job, ports):
    pre_out = pre.pre(job)
    load_client_out = load_client(pre_out, ports.read)
    build_config_out = build_config(load_client_out)
    return post.post(job, build_config_out, ports.write)
