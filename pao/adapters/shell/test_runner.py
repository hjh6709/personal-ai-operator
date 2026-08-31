import hashlib
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

from pao.domain.process import BoundedProcessResult, ProcessLimits
from pao.domain.effect import (
    CapabilityReceipt,
    CapabilityRequest,
    EffectCategory,
    EffectDescription,
    Externality,
    PaidCostClass,
    ResourceCost,
    Reversibility,
)
from pao.domain.observation import Observation, SourceRef
from pao.domain.result import ExecutionResult, ResultCard
from pao.domain.status import ExecutionStatus, VerificationStatus
from pao.ports.clock import Clock
from pao.ports.process_runner import ProcessRunner


@dataclass(frozen=True)
class TrustedTestCommand:
    id: str
    argv: tuple[str, ...]
    wall_seconds: float
    max_output_bytes: int


class TrustedTestCapability:
    def __init__(
        self,
        command: TrustedTestCommand,
        working_root: Path,
        runner: ProcessRunner,
        clock: Clock,
    ) -> None:
        self._command = command
        self._working_root = working_root.resolve()
        self._runner = runner
        self._clock = clock

    def describe_effect(self, request: CapabilityRequest) -> EffectDescription:
        self._validate_request(request)
        return EffectDescription(
            operation="shell.test",
            target=str(self._working_root),
            category=EffectCategory.MUTATE,
            reversibility=Reversibility.REVERSIBLE,
            externality=Externality.WORKING_STATE,
            sensitive_data=False,
            resource_cost=ResourceCost(1.0),
            payload_digest=_command_digest(self._command),
            target_identity_digest=None,
            consequences_digest="run-trusted-test",
            paid_cost_class=PaidCostClass.ZERO_PAID,
        )

    def _execute(self, request: CapabilityRequest) -> CapabilityReceipt:
        self._validate_request(request)
        process = _execute_command(
            self._command,
            self._working_root,
            self._runner,
        )
        observed_at = self._clock.now()
        stdout_digest = hashlib.sha256(process.stdout.encode("utf-8")).hexdigest()
        stderr_digest = hashlib.sha256(process.stderr.encode("utf-8")).hexdigest()
        observation = Observation(
            id=f"observation-{uuid4()}",
            execution_id="",
            source=SourceRef(
                locator=f"trusted-test://{self._command.id}",
                authority="TRUSTED_TEST",
                retrieved_at=observed_at,
            ),
            observed_at=observed_at,
            facts={
                "command_id": self._command.id,
                "passed": (
                    process.exit_code == 0
                    and not process.timed_out
                    and not process.output_truncated
                ),
                "exit_code": process.exit_code,
                "timed_out": process.timed_out,
                "output_truncated": process.output_truncated,
                "descendants_terminated": process.descendants_terminated,
                "stdout_sha256": stdout_digest,
                "stderr_sha256": stderr_digest,
            },
            artifact_refs=(
                f"stdout-sha256:{stdout_digest}",
                f"stderr-sha256:{stderr_digest}",
            ),
        )
        return CapabilityReceipt("", False, observation)

    def _validate_request(self, request: CapabilityRequest) -> None:
        if request.operation != "shell.test":
            raise ValueError("request operation must be shell.test")
        if Path(request.target).resolve() != self._working_root:
            raise ValueError("request cannot replace the trusted test working root")
        if dict(request.payload) != {"command_id": self._command.id}:
            raise ValueError("request must select the configured trusted test")


def run_trusted_test(
    command: TrustedTestCommand,
    working_root: Path,
    runner: ProcessRunner,
) -> ExecutionResult:
    process = _execute_command(command, working_root, runner)
    if process.timed_out:
        return _failed_unverified(
            f"Trusted test command {command.id} timed out before producing evidence."
        )
    if process.output_truncated:
        return _failed_unverified(
            f"Trusted test command {command.id} exceeded its output bound."
        )
    if process.exit_code != 0:
        return _failed_unverified(
            f"Trusted test command {command.id} exited with {process.exit_code}."
        )
    return ExecutionResult(
        execution_status=ExecutionStatus.COMPLETED,
        verification_status=VerificationStatus.NOT_CHECKED,
        result_card=ResultCard(
            result="Test process completed",
            reason="The trusted command exited successfully; outcome verification remains separate.",
            verification=VerificationStatus.NOT_CHECKED.value,
            impact="This process result is provenance, not final outcome evidence.",
            next_action="Create a current test observation before verification.",
        ),
        evidence_refs=(),
    )


def _failed_unverified(reason: str) -> ExecutionResult:
    return ExecutionResult(
        execution_status=ExecutionStatus.FAILED,
        verification_status=VerificationStatus.UNVERIFIED,
        result_card=ResultCard(
            result="Could not complete trusted test execution",
            reason=reason,
            verification=VerificationStatus.UNVERIFIED.value,
            impact="No test outcome is established.",
            next_action="Review the process failure before retrying.",
        ),
        evidence_refs=(),
    )


def _command_digest(command: TrustedTestCommand) -> str:
    material = "\0".join((command.id, *command.argv))
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def _execute_command(
    command: TrustedTestCommand,
    working_root: Path,
    runner: ProcessRunner,
) -> BoundedProcessResult:
    return runner.run(
        command.argv,
        working_root,
        {},
        ProcessLimits(command.wall_seconds, command.max_output_bytes),
    )
