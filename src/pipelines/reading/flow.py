"""Reading: the order of the steps."""
from pipelines.reading import post, pre
from pipelines.reading.fetch_mail import fetch_mail
from pipelines.reading.trim_body import trim_body


def reading(job, ports):
    pre_out = pre.pre(job)
    fetch_mail_out = fetch_mail(pre_out, ports.read)
    trim_body_out = trim_body(fetch_mail_out)
    return post.post(job, trim_body_out, ports.write)
