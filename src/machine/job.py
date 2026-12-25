"""The data passed from state to state."""
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Binding:
    """One account, tied to its provider once, in Receiving."""

    account: str
    provider: str


@dataclass(frozen=True)
class Job:
    argv: tuple[str, ...]
    run_id: str = ""
    request: dict = field(default_factory=dict)
    policy: dict = field(default_factory=dict)
    bindings: tuple[Binding, ...] = ()
    draft: dict = field(default_factory=dict)
    result: dict = field(default_factory=dict)
    failed_at: str = ""  # The first state that failed in this run.
    error: str = ""
    exit_code: int = 0
