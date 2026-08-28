from dataclasses import dataclass

from pao.domain.status import ExecutionStatus, VerificationStatus


@dataclass(frozen=True)
class ResultCard:
    result: str
    reason: str
    verification: str
    impact: str
    next_action: str | None
    evidence_trace: tuple[str, ...] = ()


@dataclass(frozen=True)
class ExecutionResult:
    execution_status: ExecutionStatus
    verification_status: VerificationStatus
    result_card: ResultCard
    evidence_refs: tuple[str, ...]
