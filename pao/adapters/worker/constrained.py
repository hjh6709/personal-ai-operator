import queue
import threading
from dataclasses import dataclass
from typing import Protocol

from pao.core.change_proposal import parse_worker_proposal
from pao.domain.plan import WorkerProposal
from pao.domain.result import ExecutionResult, ResultCard
from pao.domain.status import ExecutionStatus, VerificationStatus


class ProposalSource(Protocol):
    def generate(self, task_context: str, repository_context: str) -> str: ...


class ProposalSourceUnavailable(RuntimeError):
    pass


class ProposalSourceTimeout(ProposalSourceUnavailable):
    pass


@dataclass(frozen=True)
class WorkerAttempt:
    proposal: WorkerProposal | None
    failure: ExecutionResult | None


class ConstrainedCodingWorker:
    def __init__(self, source: ProposalSource, *, timeout_seconds: float) -> None:
        if timeout_seconds <= 0:
            raise ValueError("worker timeout must be positive")
        self._source = source
        self._timeout_seconds = timeout_seconds

    def propose(self, task_context: str, repository_context: str) -> WorkerAttempt:
        completed: queue.Queue[str | Exception] = queue.Queue(maxsize=1)

        def generate() -> None:
            try:
                completed.put(
                    self._source.generate(task_context, repository_context)
                )
            except Exception as error:
                completed.put(error)

        threading.Thread(target=generate, daemon=True).start()
        try:
            outcome = completed.get(timeout=self._timeout_seconds)
        except queue.Empty:
            return WorkerAttempt(None, _worker_failure("Selected worker timed out."))
        if isinstance(outcome, ProposalSourceTimeout):
            return WorkerAttempt(None, _worker_failure("Selected worker timed out."))
        if isinstance(outcome, ProposalSourceUnavailable):
            return WorkerAttempt(None, _worker_failure("Selected worker is unavailable."))
        if isinstance(outcome, Exception):
            raise outcome
        return WorkerAttempt(parse_worker_proposal(outcome), None)


def _worker_failure(reason: str) -> ExecutionResult:
    return ExecutionResult(
        execution_status=ExecutionStatus.FAILED,
        verification_status=VerificationStatus.UNVERIFIED,
        result_card=ResultCard(
            result="Could not obtain a worker proposal",
            reason=reason,
            verification=VerificationStatus.UNVERIFIED.value,
            impact="No proposal was accepted and no outcome is established.",
            next_action="Restore the selected proposal source before trying again.",
        ),
        evidence_refs=(),
    )
