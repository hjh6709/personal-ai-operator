from dataclasses import replace
from pathlib import Path

from pao.adapters.filesystem.observe import FileExistsCapability
from pao.core.condition_evaluator import evidence_from_observation
from pao.core.effect_broker import EffectBroker
from pao.core.result_presenter import present_result
from pao.core.spec_sanity import check_spec
from pao.core.verification import verify
from pao.domain.authority import AuthorityContext
from pao.domain.criteria import (
    ExpectedOutcome,
    ObservableCondition,
    SuccessCriterion,
    VerificationMethod,
)
from pao.domain.effect import CapabilityRequest
from pao.domain.execution import ExecutionSpec, ResourceLimits
from pao.domain.result import ExecutionResult
from pao.domain.status import ExecutionStatus
from pao.ports.clock import SystemClock


def run_direct_file_exists(
    path: Path,
    authority: AuthorityContext,
) -> ExecutionResult:
    criterion = SuccessCriterion(
        id="file-exists",
        description="The requested file exists",
        critical=True,
        outcome_id="file-present",
        observable_condition=ObservableCondition(
            source_kind="LOCAL_FILESYSTEM",
            fact_key="exists",
            operator="equals",
            expected_value=True,
        ),
        required_method=VerificationMethod.DIRECT_OBSERVATION,
    )
    spec = ExecutionSpec(
        id="m0-file-exists-spec",
        goal="Verify the requested file exists",
        expected_outcome=ExpectedOutcome("file-present", "The file exists"),
        success_criteria=(criterion,),
        constraints=(),
        resource_limits=ResourceLimits(1, 0, 5.0, 0.0),
        version=1,
    )
    findings = check_spec(spec)
    if findings:
        raise ValueError("The direct file-exists specification is structurally invalid")

    broker = EffectBroker.with_capabilities(
        {"filesystem.exists": FileExistsCapability(SystemClock())}
    )
    receipt = broker.invoke(
        "filesystem.exists",
        CapabilityRequest("filesystem.exists", str(path), {}),
        authority,
    )
    if receipt.observation is None:
        report = verify(spec, ())
        card = replace(
            present_result(ExecutionStatus.FAILED, report),
            reason="The protected filesystem observation was denied by policy.",
        )
        return ExecutionResult(
            execution_status=ExecutionStatus.FAILED,
            verification_status=report.status,
            result_card=card,
            evidence_refs=(),
        )

    observation = receipt.observation
    item = evidence_from_observation(
        criterion,
        observation,
        evidence_id=f"evidence-{observation.id}",
        producer="filesystem-observer",
        scope=spec.id,
    )
    report = verify(spec, (item,))
    card = present_result(ExecutionStatus.COMPLETED, report)
    return ExecutionResult(
        execution_status=ExecutionStatus.COMPLETED,
        verification_status=report.status,
        result_card=card,
        evidence_refs=(item.id,),
    )
