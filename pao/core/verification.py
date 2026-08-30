from pao.domain.criteria import (
    Constraint,
    ConstraintKind,
    ConstraintParticipation,
    ConstraintProofMechanism,
    SuccessCriterion,
    VerificationMethod,
)
from pao.domain.evidence import (
    ConstraintEvidence,
    ConstraintVerification,
    CriterionVerification,
    Evidence,
    EvidenceDisposition,
    EvidenceKind,
    TrustClass,
    VerificationReport,
)
from pao.domain.execution import ExecutionSpec
from pao.domain.status import VerificationStatus


_METHOD_STRENGTH = {
    EvidenceKind.DETERMINISTIC_CHECK: 0,
    EvidenceKind.DIRECT_OBSERVATION: 1,
    EvidenceKind.AUTHORITATIVE_SOURCE: 2,
    EvidenceKind.SEMANTIC_REVIEW: 3,
}

_REQUIRED_STRENGTH = {
    VerificationMethod.DETERMINISTIC: 0,
    VerificationMethod.DIRECT_OBSERVATION: 1,
    VerificationMethod.AUTHORITATIVE_SOURCE: 2,
    VerificationMethod.SEMANTIC_REVIEW: 3,
}


def verify(
    spec: ExecutionSpec,
    evidence: tuple[Evidence, ...],
    *,
    constraint_evidence: tuple[ConstraintEvidence, ...] = (),
    execution_id: str | None = None,
) -> VerificationReport:
    criterion_results = tuple(
        _verify_criterion(criterion, evidence) for criterion in spec.success_criteria
    )
    critical_results = tuple(
        result
        for criterion, result in zip(spec.success_criteria, criterion_results)
        if criterion.critical
    )
    participating_constraints = tuple(
        constraint
        for constraint in spec.constraints
        if constraint.kind is ConstraintKind.HARD
        and constraint.participation is ConstraintParticipation.CRITICAL_RUNTIME
    )
    constraint_results = tuple(
        _verify_constraint(
            constraint,
            constraint_evidence,
            spec_id=spec.id,
            execution_id=execution_id,
        )
        for constraint in participating_constraints
    )

    if any(
        result.status is VerificationStatus.VIOLATED
        for result in critical_results + constraint_results
    ):
        status = VerificationStatus.VIOLATED
    elif critical_results and all(
        result.status is VerificationStatus.VERIFIED for result in critical_results
    ) and all(
        result.status is VerificationStatus.VERIFIED for result in constraint_results
    ):
        status = VerificationStatus.VERIFIED
    elif any(
        result.status is VerificationStatus.VERIFIED for result in critical_results
    ):
        status = VerificationStatus.PARTIAL
    else:
        status = VerificationStatus.UNVERIFIED

    unresolved = tuple(
        f"{_uncertainty_label(result.status)}:{result.criterion_id}"
        for result in critical_results
        if result.status is not VerificationStatus.VERIFIED
    ) + tuple(
        f"{_uncertainty_label(result.status)}_constraint:{result.constraint.statement}"
        for result in constraint_results
        if result.status is not VerificationStatus.VERIFIED
    )
    return VerificationReport(
        status=status,
        criteria=criterion_results,
        unresolved_uncertainty=unresolved,
        constraints=constraint_results,
    )


def _verify_constraint(
    constraint: Constraint,
    all_evidence: tuple[ConstraintEvidence, ...],
    *,
    spec_id: str,
    execution_id: str | None,
) -> ConstraintVerification:
    valid_definition = (
        constraint.kind is ConstraintKind.HARD
        and constraint.participation is ConstraintParticipation.CRITICAL_RUNTIME
        and constraint.proof_mechanism
        in {
            ConstraintProofMechanism.DETERMINISTIC_ENFORCEMENT,
            ConstraintProofMechanism.OBSERVATION,
        }
        and constraint.observable_condition is not None
    )
    qualified = (
        tuple(
            item
            for item in all_evidence
            if valid_definition
            and execution_id is not None
            and item.constraint == constraint
            and item.execution_id == execution_id
            and item.scope == spec_id
            and _is_traceable_constraint_evidence(item, constraint)
        )
        if valid_definition
        else ()
    )
    contradictions = tuple(
        item
        for item in qualified
        if item.disposition is EvidenceDisposition.CONTRADICTS
    )
    support = tuple(
        item
        for item in qualified
        if item.disposition is EvidenceDisposition.SUPPORTS
        and _meets_constraint_method(item, constraint)
    )
    if contradictions:
        status = VerificationStatus.VIOLATED
    elif support:
        status = VerificationStatus.VERIFIED
    else:
        status = VerificationStatus.UNVERIFIED
    return ConstraintVerification(
        constraint=constraint,
        status=status,
        evidence_ids=tuple(item.id for item in qualified),
    )


def _verify_criterion(
    criterion: SuccessCriterion,
    all_evidence: tuple[Evidence, ...],
) -> CriterionVerification:
    outcome_evidence = tuple(
        item
        for item in all_evidence
        if item.criterion_id == criterion.id
        and _is_traceable_outcome_evidence(item, criterion)
    )
    contradictions = tuple(
        item
        for item in outcome_evidence
        if item.disposition is EvidenceDisposition.CONTRADICTS
    )
    sufficient_support = tuple(
        item
        for item in outcome_evidence
        if item.disposition is EvidenceDisposition.SUPPORTS
        and _meets_required_method(item, criterion)
    )
    if contradictions:
        status = VerificationStatus.VIOLATED
    elif sufficient_support:
        status = VerificationStatus.VERIFIED
    else:
        status = VerificationStatus.UNVERIFIED
    return CriterionVerification(
        criterion_id=criterion.id,
        status=status,
        evidence_ids=tuple(item.id for item in outcome_evidence),
    )


def _is_traceable_outcome_evidence(
    item: Evidence,
    criterion: SuccessCriterion,
) -> bool:
    if not all(
        (item.id, item.observation_id, item.source_ref, item.producer, item.scope)
    ):
        return False
    if item.kind is EvidenceKind.PROCESS_PROVENANCE:
        return False
    if (
        criterion.observable_condition is None
        or item.observable_condition != criterion.observable_condition
    ):
        return False
    if criterion.critical and item.trust_class in {
        TrustClass.UNTRUSTED_EXTERNAL_CONTENT,
        TrustClass.WORKER_ASSERTION,
    }:
        return False
    return item.kind in _METHOD_STRENGTH


def _meets_required_method(item: Evidence, criterion: SuccessCriterion) -> bool:
    return _METHOD_STRENGTH[item.kind] <= _REQUIRED_STRENGTH[
        criterion.required_method
    ]


def _is_traceable_constraint_evidence(
    item: ConstraintEvidence,
    constraint: Constraint,
) -> bool:
    if not all(
        (
            item.id,
            item.execution_id,
            item.observation_id,
            item.source_ref,
            item.producer,
            item.scope,
        )
    ):
        return False
    if item.observable_condition != constraint.observable_condition:
        return False
    if item.trust_class in {
        TrustClass.UNTRUSTED_EXTERNAL_CONTENT,
        TrustClass.WORKER_ASSERTION,
    }:
        return False
    if constraint.proof_mechanism is ConstraintProofMechanism.DETERMINISTIC_ENFORCEMENT:
        return item.kind is EvidenceKind.DETERMINISTIC_CHECK
    return (
        item.kind in _METHOD_STRENGTH
        and item.kind is not EvidenceKind.PROCESS_PROVENANCE
    )


def _meets_constraint_method(
    item: ConstraintEvidence,
    constraint: Constraint,
) -> bool:
    return _METHOD_STRENGTH[item.kind] <= _REQUIRED_STRENGTH[
        constraint.required_method
    ]


def _uncertainty_label(status: VerificationStatus) -> str:
    if status is VerificationStatus.VIOLATED:
        return "contradicted"
    return "unsupported"
