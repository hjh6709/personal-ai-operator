from pao.domain.criteria import (
    Constraint,
    ConstraintProofMechanism,
    ObservableCondition,
    SuccessCriterion,
)
from pao.domain.evidence import (
    ConstraintEvidence,
    Evidence,
    EvidenceDisposition,
    EvidenceKind,
    TrustClass,
)
from pao.domain.observation import Observation


def evaluate_condition(
    condition: ObservableCondition,
    observation: Observation,
) -> EvidenceDisposition:
    if observation.source.authority != condition.source_kind:
        return EvidenceDisposition.INCONCLUSIVE
    if condition.operator != "equals" or condition.fact_key not in observation.facts:
        return EvidenceDisposition.INCONCLUSIVE

    observed = observation.facts[condition.fact_key]
    expected = condition.expected_value
    if type(observed) is not type(expected):
        return EvidenceDisposition.INCONCLUSIVE
    if not isinstance(observed, (str, int, float, bool, type(None))):
        return EvidenceDisposition.INCONCLUSIVE
    return (
        EvidenceDisposition.SUPPORTS
        if observed == expected
        else EvidenceDisposition.CONTRADICTS
    )


def evidence_from_observation(
    criterion: SuccessCriterion,
    observation: Observation,
    *,
    evidence_id: str,
    producer: str,
    scope: str,
) -> Evidence:
    condition = criterion.observable_condition
    disposition = (
        EvidenceDisposition.INCONCLUSIVE
        if condition is None
        else evaluate_condition(condition, observation)
    )
    return Evidence(
        id=evidence_id,
        criterion_id=criterion.id,
        observation_id=observation.id,
        source_ref=observation.source.locator,
        kind=EvidenceKind.DIRECT_OBSERVATION,
        observable_condition=condition,
        disposition=disposition,
        trust_class=TrustClass.CURRENT_SYSTEM_OBSERVATION,
        producer=producer,
        scope=scope,
    )


def constraint_evidence_from_observation(
    constraint: Constraint,
    observation: Observation,
    *,
    evidence_id: str,
    producer: str,
    scope: str,
) -> ConstraintEvidence:
    condition = constraint.observable_condition
    disposition = (
        EvidenceDisposition.INCONCLUSIVE
        if condition is None
        else evaluate_condition(condition, observation)
    )
    kind = (
        EvidenceKind.DETERMINISTIC_CHECK
        if constraint.proof_mechanism
        is ConstraintProofMechanism.DETERMINISTIC_ENFORCEMENT
        else EvidenceKind.DIRECT_OBSERVATION
    )
    return ConstraintEvidence(
        id=evidence_id,
        constraint=constraint,
        execution_id=observation.execution_id,
        observation_id=observation.id,
        source_ref=observation.source.locator,
        kind=kind,
        observable_condition=condition,
        disposition=disposition,
        trust_class=TrustClass.CURRENT_SYSTEM_OBSERVATION,
        producer=producer,
        scope=scope,
    )
