from dataclasses import dataclass

from pao.core.change_proposal import parse_worker_proposal
from pao.domain.observation import Observation
from pao.domain.plan import WorkerProposal
from pao.domain.result import ExecutionResult, ResultCard
from pao.domain.status import ExecutionStatus, VerificationStatus
from pao.ports.model_provider import (
    ModelProviderTimeout as ProposalSourceTimeout,
    ModelProviderUnavailable as ProposalSourceUnavailable,
    ModelRequest,
)


@dataclass(frozen=True)
class WorkerAttempt:
    proposal: WorkerProposal | None
    failure: ExecutionResult | None


class ConstrainedCodingWorker:
    def __init__(
        self,
        *,
        max_task_context_bytes: int,
        max_repository_context_bytes: int,
    ) -> None:
        if max_task_context_bytes <= 0 or max_repository_context_bytes <= 0:
            raise ValueError("worker context bounds must be positive")
        self._max_task_context_bytes = max_task_context_bytes
        self._max_repository_context_bytes = max_repository_context_bytes

    def prepare_request(
        self,
        task_context: str,
        repository_context: str,
    ) -> ModelRequest:
        _require_bounded_text(
            "task",
            task_context,
            self._max_task_context_bytes,
        )
        _require_bounded_text(
            "repository",
            repository_context,
            self._max_repository_context_bytes,
        )
        return ModelRequest(task_context, repository_context)

    def parse_observation(self, observation: Observation) -> WorkerAttempt:
        if observation.source.authority != "MODEL_PROVIDER":
            return WorkerAttempt(
                None,
                _worker_failure("Selected worker returned an untrusted response."),
            )
        status = observation.facts.get("status")
        if status == "timeout":
            return WorkerAttempt(None, _worker_failure("Selected worker timed out."))
        if status == "unavailable":
            return WorkerAttempt(
                None,
                _worker_failure("Selected worker is unavailable."),
            )
        output = observation.facts.get("output_text")
        if status != "completed" or not isinstance(output, str):
            return WorkerAttempt(
                None,
                _worker_failure("Selected worker returned a malformed response."),
            )
        return WorkerAttempt(parse_worker_proposal(output), None)


def _require_bounded_text(label: str, value: str, maximum_bytes: int) -> None:
    if not isinstance(value, str):
        raise ValueError(f"worker {label} context must be text")
    if len(value.encode("utf-8")) > maximum_bytes:
        raise ValueError(f"worker {label} context exceeds its bound")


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
