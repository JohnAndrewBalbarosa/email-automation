"""Every address is real in form, not too many, and allowed by the policy. To and Cc count together."""
from email.utils import parseaddr


def check_recipients(mail: dict) -> dict:
    policy, everyone = mail["policy"], [*mail["to"], *mail["cc"]]
    if not mail["to"]:
        raise ValueError("At least one recipient is required.")
    domains = [_domain(address) for address in everyone]
    if len(everyone) > int(policy["max_recipients"]):
        raise ValueError("Recipient count exceeds policy.")
    trusted = {domain.lower() for domain in policy["trusted_recipient_domains"]}
    if trusted and policy["block_untrusted_recipient_domains"] and not trusted.issuperset(domains):
        raise ValueError("A recipient domain is not trusted by policy.")
    return mail


def _domain(address: str) -> str:
    parsed = parseaddr(address)[1]
    if "@" not in parsed or "\r" in address or "\n" in address:
        raise ValueError("Invalid email address.")
    return parsed.rsplit("@", 1)[1].lower()
