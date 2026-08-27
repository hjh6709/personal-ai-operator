from dataclasses import dataclass


@dataclass(frozen=True)
class ResultCard:
    result: str
    reason: str
    verification: str
    impact: str
    next_action: str | None
    evidence_trace: tuple[str, ...] = ()
