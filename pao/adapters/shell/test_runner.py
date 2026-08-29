from dataclasses import dataclass
from pathlib import Path

from pao.domain.process import ProcessLimits
from pao.domain.result import ExecutionResult, ResultCard
from pao.domain.status import ExecutionStatus, VerificationStatus
from pao.ports.process_runner import ProcessRunner


@dataclass(frozen=True)
class TrustedTestCommand:
    id: str
    argv: tuple[str, ...]
    wall_seconds: float
    max_output_bytes: int


def run_trusted_test(
    command: TrustedTestCommand,
    working_root: Path,
    runner: ProcessRunner,
) -> ExecutionResult:
    process = runner.run(
        command.argv,
        working_root,
        {},
        ProcessLimits(command.wall_seconds, command.max_output_bytes),
    )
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
