from pao.domain.evidence import VerificationReport
from pao.domain.result import ResultCard
from pao.domain.status import ExecutionStatus, VerificationStatus


_MAX_TRACE_ITEMS = 20


def present_result(
    execution_status: ExecutionStatus,
    report: VerificationReport,
    include_details: bool = False,
) -> ResultCard:
    failed_criteria = tuple(
        item.criterion_id
        for item in report.criteria
        if item.status is VerificationStatus.VIOLATED
    )
    unsupported_criteria = tuple(
        item.criterion_id
        for item in report.criteria
        if item.status is VerificationStatus.UNVERIFIED
    )
    failed_constraints = tuple(
        item.constraint.statement
        for item in report.constraints
        if item.status is VerificationStatus.VIOLATED
    )
    unsupported_constraints = tuple(
        item.constraint.statement
        for item in report.constraints
        if item.status is VerificationStatus.UNVERIFIED
    )

    if report.status is VerificationStatus.VIOLATED:
        result = "Verification violated"
        reason = "Contradicted critical requirements: " + _names_or_unknown(
            failed_criteria + failed_constraints
        )
        impact = "The observed execution conflicts with a critical requirement."
        next_action = "Resolve the contradiction before claiming completion."
    elif execution_status is ExecutionStatus.WAITING:
        result = "User decision required"
        reason = "Execution is waiting for required input or approval."
        impact = "No further planned work is being scheduled."
        next_action = "Provide the requested decision."
    elif execution_status in {ExecutionStatus.FAILED, ExecutionStatus.ABORTED}:
        result = "Could not complete"
        reason = f"Execution ended with status {execution_status.value}."
        impact = "The requested outcome is not established."
        next_action = "Review the failure and any unknown impact."
    elif execution_status is ExecutionStatus.COMPLETED:
        result, reason, impact, next_action = _completed_copy(
            report.status,
            unsupported_criteria + unsupported_constraints,
        )
    elif execution_status is ExecutionStatus.RUNNING:
        result = "Execution in progress"
        reason = "Planned work has not reached a terminal state."
        impact = "No completion claim is available."
        next_action = None
    else:
        result = "Execution pending"
        reason = "Execution has not started."
        impact = "No outcome has been established."
        next_action = None

    return ResultCard(
        result=result,
        reason=reason,
        verification=report.status.value,
        impact=impact,
        next_action=next_action,
        evidence_trace=_evidence_trace(report) if include_details else (),
    )


def _completed_copy(
    status: VerificationStatus,
    unsupported_criteria: tuple[str, ...],
) -> tuple[str, str, str, str | None]:
    if status is VerificationStatus.VERIFIED:
        return (
            "Completed and verified",
            "Every critical criterion and participating constraint has sufficient evidence.",
            "Planned work stopped with the required outcome verified.",
            None,
        )
    if status is VerificationStatus.PARTIAL:
        return (
            "Completed, but only partially verified",
            "Unsupported critical requirements: "
            + _names_or_unknown(unsupported_criteria),
            "Some critical outcomes remain uncertain.",
            "Collect evidence for the unsupported critical criteria.",
        )
    if status is VerificationStatus.UNVERIFIED:
        return (
            "Completed, but unverified",
            "No sufficient critical outcome evidence is available.",
            "Work stopped, but the requested outcome is not established.",
            "Collect current outcome evidence before relying on the result.",
        )
    return (
        "Completed, verification not checked",
        "Verification has not run.",
        "Work stopped without a verification claim.",
        "Run verification before relying on the result.",
    )


def _names_or_unknown(names: tuple[str, ...]) -> str:
    return ", ".join(names) if names else "unknown"


def _evidence_trace(report: VerificationReport) -> tuple[str, ...]:
    seen: set[str] = set()
    trace: list[str] = []
    for criterion in report.criteria:
        for evidence_id in criterion.evidence_ids:
            if evidence_id not in seen:
                seen.add(evidence_id)
                trace.append(evidence_id)
                if len(trace) == _MAX_TRACE_ITEMS:
                    return tuple(trace)
    for constraint in report.constraints:
        for evidence_id in constraint.evidence_ids:
            if evidence_id not in seen:
                seen.add(evidence_id)
                trace.append(evidence_id)
                if len(trace) == _MAX_TRACE_ITEMS:
                    return tuple(trace)
    return tuple(trace)
