from pao.domain.criteria import ObservableCondition, SuccessCriterion
from pao.domain.evidence import (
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
