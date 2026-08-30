import unittest
from dataclasses import replace
from datetime import UTC, datetime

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
from pao.domain.evidence import (
    ConstraintEvidence,
    Evidence,
    EvidenceDisposition,
    EvidenceKind,
    TrustClass,
)
from pao.domain.execution import ExecutionSpec, ResourceLimits
from pao.domain.observation import (
    Observation,
    SourceRef,
    normalize_filesystem_facts,
    normalize_test_facts,
)
from pao.domain.status import VerificationStatus


def criterion(
    criterion_id: str,
    *,
    critical: bool = True,
    method: VerificationMethod = VerificationMethod.DIRECT_OBSERVATION,
) -> SuccessCriterion:
    return SuccessCriterion(
        id=criterion_id,
        description=f"Criterion {criterion_id}",
        critical=critical,
        outcome_id="outcome",
        observable_condition=ObservableCondition(
            source_kind="LOCAL_FILESYSTEM",
            fact_key="exists",
            operator="equals",
            expected_value=True,
        ),
        required_method=method,
    )


def spec(
    *criteria: SuccessCriterion,
    constraints: tuple[Constraint, ...] = (),
) -> ExecutionSpec:
    return ExecutionSpec(
        id="spec-1",
        goal="Verify the requested outcome",
        expected_outcome=ExpectedOutcome("outcome", "Requested outcome"),
        success_criteria=criteria,
        constraints=constraints,
        resource_limits=ResourceLimits(1, 0, 5.0, 0.0),
        version=1,
    )


def observation() -> Observation:
    observed_at = datetime(2026, 8, 28, tzinfo=UTC)
    return Observation(
        id="observation-1",
        execution_id="execution-1",
        source=SourceRef(
            locator="local:///requested/path",
            authority="LOCAL_FILESYSTEM",
            retrieved_at=observed_at,
        ),
        observed_at=observed_at,
        facts={"exists": True},
        artifact_refs=(),
    )


def evidence(
    criterion_id: str,
    *,
    evidence_id: str = "evidence-1",
    disposition: EvidenceDisposition = EvidenceDisposition.SUPPORTS,
    kind: EvidenceKind = EvidenceKind.DIRECT_OBSERVATION,
    trust_class: TrustClass = TrustClass.CURRENT_SYSTEM_OBSERVATION,
) -> Evidence:
    observed = observation()
    return Evidence(
        id=evidence_id,
        criterion_id=criterion_id,
        observation_id=observed.id,
        source_ref=observed.source.locator,
        kind=kind,
        observable_condition=criterion("evidence-condition").observable_condition,
        disposition=disposition,
        trust_class=trust_class,
        producer="m0-test",
        scope="spec-1",
    )


def runtime_constraint(
    *,
    mechanism: ConstraintProofMechanism = ConstraintProofMechanism.OBSERVATION,
) -> Constraint:
    return Constraint(
        kind=ConstraintKind.HARD,
        statement="Required execution boundary remained intact",
        source="user",
        participation=ConstraintParticipation.CRITICAL_RUNTIME,
        proof_mechanism=mechanism,
        observable_condition=ObservableCondition(
            source_kind="OPERATOR_EXECUTION_AUDIT",
            fact_key="boundary_preserved",
            operator="equals",
            expected_value=True,
        ),
        required_method=(
            VerificationMethod.DETERMINISTIC
            if mechanism is ConstraintProofMechanism.DETERMINISTIC_ENFORCEMENT
            else VerificationMethod.DIRECT_OBSERVATION
        ),
    )


def constraint_evidence(
    constraint: Constraint,
    *,
    disposition: EvidenceDisposition = EvidenceDisposition.SUPPORTS,
    kind: EvidenceKind = EvidenceKind.DETERMINISTIC_CHECK,
    trust_class: TrustClass = TrustClass.CURRENT_SYSTEM_OBSERVATION,
    execution_id: str = "execution-1",
    scope: str = "spec-1",
) -> ConstraintEvidence:
    return ConstraintEvidence(
        id="constraint-evidence-1",
        constraint=constraint,
        execution_id=execution_id,
        observation_id="constraint-observation-1",
        source_ref="audit://execution-1/effects",
        kind=kind,
        observable_condition=constraint.observable_condition,
        disposition=disposition,
        trust_class=trust_class,
        producer="operator-audit",
        scope=scope,
    )


class VerificationAggregationTest(unittest.TestCase):
    def test_all_critical_criteria_supported_is_verified(self) -> None:
        report = verify(
            spec(criterion("one"), criterion("two")),
            (evidence("one"), evidence("two", evidence_id="evidence-2")),
        )

        self.assertEqual(VerificationStatus.VERIFIED, report.status)
        self.assertEqual(
            (VerificationStatus.VERIFIED, VerificationStatus.VERIFIED),
            tuple(item.status for item in report.criteria),
        )

    def test_one_proven_and_one_unsupported_critical_criterion_is_partial(self) -> None:
        report = verify(
            spec(criterion("one"), criterion("two")),
            (evidence("one"),),
        )

        self.assertEqual(VerificationStatus.PARTIAL, report.status)

    def test_no_sufficient_critical_evidence_is_unverified(self) -> None:
        report = verify(spec(criterion("one")), ())

        self.assertEqual(VerificationStatus.UNVERIFIED, report.status)

    def test_critical_contradiction_is_violated(self) -> None:
        report = verify(
            spec(criterion("one")),
            (evidence("one", disposition=EvidenceDisposition.CONTRADICTS),),
        )

        self.assertEqual(VerificationStatus.VIOLATED, report.status)

    def test_support_does_not_override_critical_contradiction(self) -> None:
        report = verify(
            spec(criterion("one")),
            (
                evidence("one", evidence_id="support"),
                evidence(
                    "one",
                    evidence_id="contradiction",
                    disposition=EvidenceDisposition.CONTRADICTS,
                ),
            ),
        )

        self.assertEqual(VerificationStatus.VIOLATED, report.status)

    def test_weaker_but_trusted_outcome_contradiction_blocks_verified(self) -> None:
        report = verify(
            spec(criterion("one", method=VerificationMethod.DETERMINISTIC)),
            (
                evidence("one", kind=EvidenceKind.DETERMINISTIC_CHECK),
                evidence(
                    "one",
                    evidence_id="semantic-contradiction",
                    kind=EvidenceKind.SEMANTIC_REVIEW,
                    disposition=EvidenceDisposition.CONTRADICTS,
                ),
            ),
        )

        self.assertEqual(VerificationStatus.VIOLATED, report.status)

    def test_evidence_linked_to_wrong_criterion_does_not_satisfy_target(self) -> None:
        report = verify(spec(criterion("one")), (evidence("other"),))

        self.assertEqual(VerificationStatus.UNVERIFIED, report.status)

    def test_contradiction_for_different_observable_condition_is_ignored(self) -> None:
        different_condition = ObservableCondition(
            source_kind="LOCAL_FILESYSTEM",
            fact_key="is_directory",
            operator="equals",
            expected_value=True,
        )
        unrelated = replace(
            evidence("one", disposition=EvidenceDisposition.CONTRADICTS),
            observable_condition=different_condition,
        )

        report = verify(spec(criterion("one")), (unrelated,))

        self.assertEqual(VerificationStatus.UNVERIFIED, report.status)

    def test_worker_assertion_alone_cannot_satisfy_critical_criterion(self) -> None:
        report = verify(
            spec(criterion("one")),
            (evidence("one", trust_class=TrustClass.WORKER_ASSERTION),),
        )

        self.assertEqual(VerificationStatus.UNVERIFIED, report.status)

    def test_process_provenance_cannot_prove_outcome(self) -> None:
        report = verify(
            spec(criterion("one")),
            (evidence("one", kind=EvidenceKind.PROCESS_PROVENANCE),),
        )

        self.assertEqual(VerificationStatus.UNVERIFIED, report.status)

    def test_missing_observation_reference_is_not_accepted(self) -> None:
        unlinked = replace(evidence("one"), observation_id="")

        report = verify(spec(criterion("one")), (unlinked,))

        self.assertEqual(VerificationStatus.UNVERIFIED, report.status)

    def test_missing_source_reference_is_not_accepted(self) -> None:
        unlinked = replace(evidence("one"), source_ref="")

        report = verify(spec(criterion("one")), (unlinked,))

        self.assertEqual(VerificationStatus.UNVERIFIED, report.status)

    def test_weaker_method_does_not_meet_required_method(self) -> None:
        report = verify(
            spec(criterion("one", method=VerificationMethod.DETERMINISTIC)),
            (evidence("one", kind=EvidenceKind.DIRECT_OBSERVATION),),
        )

        self.assertEqual(VerificationStatus.UNVERIFIED, report.status)

    def test_stronger_method_meets_required_method(self) -> None:
        report = verify(
            spec(criterion("one", method=VerificationMethod.DIRECT_OBSERVATION)),
            (evidence("one", kind=EvidenceKind.DETERMINISTIC_CHECK),),
        )

        self.assertEqual(VerificationStatus.VERIFIED, report.status)

    def test_inconclusive_evidence_is_not_positive_evidence(self) -> None:
        report = verify(
            spec(criterion("one")),
            (evidence("one", disposition=EvidenceDisposition.INCONCLUSIVE),),
        )

        self.assertEqual(VerificationStatus.UNVERIFIED, report.status)

    def test_noncritical_contradiction_does_not_override_verified_critical_result(self) -> None:
        report = verify(
            spec(criterion("critical"), criterion("optional", critical=False)),
            (
                evidence("critical"),
                evidence(
                    "optional",
                    evidence_id="optional-contradiction",
                    disposition=EvidenceDisposition.CONTRADICTS,
                ),
            ),
        )

        self.assertEqual(VerificationStatus.VERIFIED, report.status)

    def test_filesystem_facts_are_normalized_to_typed_fields(self) -> None:
        facts = normalize_filesystem_facts(
            {"canonical_path": "/tmp/example", "exists": True}
        )

        self.assertEqual(("/tmp/example", True), (facts.canonical_path, facts.exists))

    def test_test_facts_are_normalized_to_typed_fields(self) -> None:
        facts = normalize_test_facts({"exit_code": 0, "passed": 7, "failed": 0})

        self.assertEqual((0, 7, 0), (facts.exit_code, facts.passed, facts.failed))

    def test_malformed_normalized_fact_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            normalize_filesystem_facts(
                {"canonical_path": "/tmp/example", "exists": "yes"}
            )

    def test_observable_runtime_constraint_requires_qualified_support(self) -> None:
        constraint = runtime_constraint()
        report = verify(
            spec(criterion("one"), constraints=(constraint,)),
            (evidence("one"),),
            constraint_evidence=(
                constraint_evidence(
                    constraint,
                    kind=EvidenceKind.DIRECT_OBSERVATION,
                ),
            ),
            execution_id="execution-1",
        )

        self.assertEqual(VerificationStatus.VERIFIED, report.status)
        self.assertEqual(VerificationStatus.VERIFIED, report.constraints[0].status)

    def test_contradicted_runtime_constraint_is_violated(self) -> None:
        constraint = runtime_constraint()
        report = verify(
            spec(criterion("one"), constraints=(constraint,)),
            (evidence("one"),),
            constraint_evidence=(
                constraint_evidence(
                    constraint,
                    disposition=EvidenceDisposition.CONTRADICTS,
                    kind=EvidenceKind.DIRECT_OBSERVATION,
                ),
            ),
            execution_id="execution-1",
        )

        self.assertEqual(VerificationStatus.VIOLATED, report.status)

    def test_missing_runtime_constraint_evidence_blocks_verified(self) -> None:
        constraint = runtime_constraint()

        report = verify(
            spec(criterion("one"), constraints=(constraint,)),
            (evidence("one"),),
            execution_id="execution-1",
        )

        self.assertNotEqual(VerificationStatus.VERIFIED, report.status)
        self.assertEqual(VerificationStatus.UNVERIFIED, report.constraints[0].status)

    def test_deterministic_constraint_requires_current_enforcement_evidence(self) -> None:
        constraint = runtime_constraint(
            mechanism=ConstraintProofMechanism.DETERMINISTIC_ENFORCEMENT
        )
        current = verify(
            spec(criterion("one"), constraints=(constraint,)),
            (evidence("one"),),
            constraint_evidence=(constraint_evidence(constraint),),
            execution_id="execution-1",
        )
        wrong_execution = verify(
            spec(criterion("one"), constraints=(constraint,)),
            (evidence("one"),),
            constraint_evidence=(
                constraint_evidence(constraint, execution_id="prior-execution"),
            ),
            execution_id="execution-1",
        )

        self.assertEqual(VerificationStatus.VERIFIED, current.status)
        self.assertNotEqual(VerificationStatus.VERIFIED, wrong_execution.status)

    def test_invalid_participating_constraint_cannot_verify(self) -> None:
        invalid = replace(
            runtime_constraint(),
            proof_mechanism=None,
            observable_condition=None,
        )

        report = verify(
            spec(criterion("one"), constraints=(invalid,)),
            (evidence("one"),),
            execution_id="execution-1",
        )

        self.assertNotEqual(VerificationStatus.VERIFIED, report.status)

    def test_worker_assertion_cannot_satisfy_runtime_constraint(self) -> None:
        constraint = runtime_constraint()
        report = verify(
            spec(criterion("one"), constraints=(constraint,)),
            (evidence("one"),),
            constraint_evidence=(
                constraint_evidence(
                    constraint,
                    kind=EvidenceKind.DIRECT_OBSERVATION,
                    trust_class=TrustClass.WORKER_ASSERTION,
                ),
            ),
            execution_id="execution-1",
        )

        self.assertNotEqual(VerificationStatus.VERIFIED, report.status)

    def test_wrong_scope_or_incomparable_constraint_proof_cannot_satisfy(self) -> None:
        constraint = runtime_constraint()
        for item in (
            constraint_evidence(
                constraint,
                kind=EvidenceKind.DIRECT_OBSERVATION,
                scope="other-spec",
            ),
            replace(
                constraint_evidence(
                    constraint,
                    kind=EvidenceKind.DIRECT_OBSERVATION,
                ),
                observable_condition=replace(
                    constraint.observable_condition,
                    fact_key="different_fact",
                ),
            ),
        ):
            with self.subTest(item=item):
                report = verify(
                    spec(criterion("one"), constraints=(constraint,)),
                    (evidence("one"),),
                    constraint_evidence=(item,),
                    execution_id="execution-1",
                )
                self.assertNotEqual(VerificationStatus.VERIFIED, report.status)

    def test_legacy_descriptive_constraint_preserves_existing_verification(self) -> None:
        descriptive = Constraint(
            ConstraintKind.HARD,
            "Legacy descriptive constraint",
            "user",
        )

        report = verify(
            spec(criterion("one"), constraints=(descriptive,)),
            (evidence("one"),),
        )

        self.assertEqual(VerificationStatus.VERIFIED, report.status)
        self.assertEqual((), report.constraints)

    def test_constraint_proof_cannot_replace_success_criterion_evidence(self) -> None:
        constraint = runtime_constraint()

        report = verify(
            spec(criterion("one"), constraints=(constraint,)),
            (),
            constraint_evidence=(
                constraint_evidence(
                    constraint,
                    kind=EvidenceKind.DIRECT_OBSERVATION,
                ),
            ),
            execution_id="execution-1",
        )

        self.assertNotEqual(VerificationStatus.VERIFIED, report.status)


if __name__ == "__main__":
    unittest.main()
