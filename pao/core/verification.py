from pao.domain.criteria import SuccessCriterion, VerificationMethod
from pao.domain.evidence import (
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
) -> VerificationReport:
    criterion_results = tuple(
        _verify_criterion(criterion, evidence) for criterion in spec.success_criteria
    )
    critical_results = tuple(
        result
        for criterion, result in zip(spec.success_criteria, criterion_results)
        if criterion.critical
    )

    if any(result.status is VerificationStatus.VIOLATED for result in critical_results):
        status = VerificationStatus.VIOLATED
    elif critical_results and all(
        result.status is VerificationStatus.VERIFIED for result in critical_results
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
    )
    return VerificationReport(
        status=status,
        criteria=criterion_results,
        unresolved_uncertainty=unresolved,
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


def _uncertainty_label(status: VerificationStatus) -> str:
    if status is VerificationStatus.VIOLATED:
        return "contradicted"
    return "unsupported"
