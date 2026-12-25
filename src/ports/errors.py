"""Errors every adapter speaks. They say what is known about the outside after a failure."""


class NotStarted(RuntimeError):
    """The call never began, so nothing outside has changed."""


class CallFailed(RuntimeError):
    """The other side answered with a failure."""


class CallTimeout(RuntimeError):
    """No answer in time. Whether it happened is unknown."""
