"""Did it really happen? Looks at what was found and at how the call ended.

ended: failed = the other side said no; timeout = no answer, but trying again later does no harm;
lost = no answer and trying again could send a mail twice, so it never settles by waiting.
"""

SETTLED_AFTER = 600  # Seconds. After a lost answer the other side may still be working on it.


def decide_outcome(looked: dict) -> dict:
    if looked["remote"]["found"]:
        verdict = "sent"
    elif looked["ended"] == "failed" or looked["ended"] == "timeout" and looked["age"] > SETTLED_AFTER:
        verdict = "not_sent"
    else:
        verdict = "unknown"
    return {**looked, "verdict": verdict}
