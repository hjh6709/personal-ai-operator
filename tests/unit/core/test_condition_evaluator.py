import unittest
from dataclasses import replace
from datetime import UTC, datetime

from pao.core.condition_evaluator import (
    constraint_evidence_from_observation,
    evaluate_condition,
    evidence_from_observation,
)
from pao.core.verification import verify
from pao.domain.criteria import (
    Constraint,
    ConstraintKind,
    ConstraintParticipation,
    ConstraintProofMechanism,
    ExpectedOutcome,
    ObservableCondition,
    SuccessCriterion,
    VerificationMethod,
)
from pao.domain.evidence import EvidenceDisposition
from pao.domain.execution import ExecutionSpec, ResourceLimits
from pao.domain.observation import Observation, SourceRef
from pao.domain.status import VerificationStatus


def condition(**changes: object) -> ObservableCondition:
    values = {
        "source_kind": "LOCAL_FILESYSTEM",
        "fact_key": "exists",
        "operator": "equals",
        "expected_value": True,
    }
    values.update(changes)
    return ObservableCondition(**values)


def observation(**changes: object) -> Observation:
    observed_at = datetime(2026, 8, 28, tzinfo=UTC)
    values = {
        "id": "observation-1",
        "execution_id": "execution-1",
        "source": SourceRef(
            locator="local:///tmp/example",
            authority="LOCAL_FILESYSTEM",
            retrieved_at=observed_at,
        ),
        "observed_at": observed_at,
        "facts": {"canonical_path": "/tmp/example", "exists": True},
        "artifact_refs": (),
    }
    values.update(changes)
    return Observation(**values)


def success_criterion() -> SuccessCriterion:
    return SuccessCriterion(
        id="file-exists",
        description="The requested file exists",
        critical=True,
        outcome_id="file-present",
        observable_condition=condition(),
        required_method=VerificationMethod.DIRECT_OBSERVATION,
    )


def execution_spec() -> ExecutionSpec:
    return ExecutionSpec(
        id="spec-1",
        goal="Verify the requested file exists",
        expected_outcome=ExpectedOutcome("file-present", "The file exists"),
        success_criteria=(success_criterion(),),
        constraints=(),
        resource_limits=ResourceLimits(1, 0, 5.0, 0.0),
        version=1,
    )


class ConditionEvaluatorTest(unittest.TestCase):
    def test_equal_current_fact_supports_criterion(self) -> None:
        disposition = evaluate_condition(condition(), observation())

        self.assertEqual(EvidenceDisposition.SUPPORTS, disposition)

    def test_comparable_unequal_current_fact_contradicts_criterion(self) -> None:
        disposition = evaluate_condition(
            condition(),
            observation(facts={"canonical_path": "/tmp/example", "exists": False}),
        )

        self.assertEqual(EvidenceDisposition.CONTRADICTS, disposition)

    def test_missing_fact_is_inconclusive(self) -> None:
        disposition = evaluate_condition(
            condition(),
            observation(facts={"canonical_path": "/tmp/example"}),
        )

        self.assertEqual(EvidenceDisposition.INCONCLUSIVE, disposition)

    def test_incompatible_fact_type_is_inconclusive(self) -> None:
        disposition = evaluate_condition(
            condition(),
            observation(facts={"exists": 1}),
        )

        self.assertEqual(EvidenceDisposition.INCONCLUSIVE, disposition)

    def test_wrong_source_kind_is_inconclusive(self) -> None:
        unrelated_source = replace(observation().source, authority="TEST_RUNNER")

        disposition = evaluate_condition(
            condition(),
            observation(source=unrelated_source),
        )

        self.assertEqual(EvidenceDisposition.INCONCLUSIVE, disposition)

    def test_unsupported_operator_is_inconclusive(self) -> None:
        disposition = evaluate_condition(
            condition(operator="contains"),
            observation(),
        )

        self.assertEqual(EvidenceDisposition.INCONCLUSIVE, disposition)

    def test_evidence_provenance_is_derived_from_one_observation(self) -> None:
        observed = observation()

        item = evidence_from_observation(
            success_criterion(),
            observed,
            evidence_id="evidence-1",
            producer="filesystem-observer",
            scope="spec-1",
        )

        self.assertEqual(
            (
                observed.id,
                observed.source.locator,
                success_criterion().observable_condition,
                EvidenceDisposition.SUPPORTS,
            ),
            (
                item.observation_id,
                item.source_ref,
                item.observable_condition,
                item.disposition,
            ),
        )

    def test_unrelated_condition_contradiction_cannot_violate_criterion(self) -> None:
        observed = observation(facts={"is_directory": False})
        unrelated_criterion = replace(
            success_criterion(),
            observable_condition=condition(fact_key="is_directory"),
        )
        unrelated = evidence_from_observation(
            unrelated_criterion,
            observed,
            evidence_id="unrelated",
            producer="filesystem-observer",
            scope="spec-1",
        )
        forged_link = replace(unrelated, criterion_id="file-exists")

        report = verify(execution_spec(), (forged_link,))

        self.assertEqual(VerificationStatus.UNVERIFIED, report.status)

    def test_constraint_evidence_provenance_is_derived_from_one_observation(self) -> None:
        observed = replace(
            observation(),
            source=replace(
                observation().source,
                authority="OPERATOR_EXECUTION_AUDIT",
            ),
            facts={"boundary_preserved": True},
        )
        constraint = Constraint(
            kind=ConstraintKind.HARD,
            statement="Boundary remains intact",
            source="user",
            participation=ConstraintParticipation.CRITICAL_RUNTIME,
            proof_mechanism=ConstraintProofMechanism.DETERMINISTIC_ENFORCEMENT,
            observable_condition=ObservableCondition(
                source_kind="OPERATOR_EXECUTION_AUDIT",
                fact_key="boundary_preserved",
                operator="equals",
                expected_value=True,
            ),
            required_method=VerificationMethod.DETERMINISTIC,
        )

        item = constraint_evidence_from_observation(
            constraint,
            observed,
            evidence_id="constraint-evidence-1",
            producer="operator-audit",
            scope="spec-1",
        )

        self.assertEqual(observed.execution_id, item.execution_id)
        self.assertEqual(observed.id, item.observation_id)
        self.assertEqual(observed.source.locator, item.source_ref)
        self.assertEqual(EvidenceDisposition.SUPPORTS, item.disposition)


if __name__ == "__main__":
    unittest.main()
