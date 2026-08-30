import unittest
from dataclasses import FrozenInstanceError, replace

from pao.core.spec_sanity import check_spec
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
from pao.domain.execution import ExecutionSpec, ResourceLimits


def valid_spec() -> ExecutionSpec:
    return ExecutionSpec(
        id="spec-1",
        goal="Verify that the required file exists",
        expected_outcome=ExpectedOutcome("file-present", "The file exists"),
        success_criteria=(
            SuccessCriterion(
                id="file-exists",
                description="The target exists",
                critical=True,
                outcome_id="file-present",
                observable_condition=ObservableCondition(
                    source_kind="LOCAL_FILESYSTEM",
                    fact_key="exists",
                    operator="equals",
                    expected_value=True,
                ),
                required_method=VerificationMethod.DIRECT_OBSERVATION,
            ),
        ),
        constraints=(
            Constraint(
                kind=ConstraintKind.HARD,
                statement="Observe only the requested target",
                source="user",
            ),
        ),
        resource_limits=ResourceLimits(1, 0, 5.0, 0.0),
        version=1,
    )


def codes(candidate: ExecutionSpec, prior: ExecutionSpec | None = None) -> set[str]:
    return {finding.code for finding in check_spec(candidate, prior)}


class SpecSanityTest(unittest.TestCase):
    def test_valid_initial_spec_has_no_findings(self) -> None:
        self.assertEqual((), check_spec(valid_spec()))

    def test_no_criteria_is_structurally_invalid(self) -> None:
        self.assertIn("NO_CRITERIA", codes(replace(valid_spec(), success_criteria=())))

    def test_critical_criterion_requires_observable_condition(self) -> None:
        criterion = replace(valid_spec().success_criteria[0], observable_condition=None)
        candidate = replace(valid_spec(), success_criteria=(criterion,))

        self.assertIn("CRITICAL_NOT_OBSERVABLE", codes(candidate))

    def test_noncritical_criterion_may_omit_observable_condition(self) -> None:
        criterion = replace(
            valid_spec().success_criteria[0],
            critical=False,
            observable_condition=None,
        )
        candidate = replace(valid_spec(), success_criteria=(criterion,))

        self.assertNotIn("CRITICAL_NOT_OBSERVABLE", codes(candidate))

    def test_removed_critical_criterion_is_reported(self) -> None:
        prior = valid_spec()
        candidate = replace(prior, success_criteria=(), version=2)

        self.assertIn("CRITICAL_CRITERION_REMOVED", codes(candidate, prior))

    def test_removed_hard_constraint_is_reported(self) -> None:
        prior = valid_spec()
        candidate = replace(prior, constraints=(), version=2)

        self.assertIn("HARD_CONSTRAINT_REMOVED", codes(candidate, prior))

    def test_expected_outcome_id_change_is_reported_without_authorization_judgment(self) -> None:
        prior = valid_spec()
        updated_criterion = replace(prior.success_criteria[0], outcome_id="other")
        candidate = replace(
            prior,
            expected_outcome=ExpectedOutcome("other", "A different outcome"),
            success_criteria=(updated_criterion,),
            version=2,
        )

        self.assertEqual({"EXPECTED_OUTCOME_CHANGED"}, codes(candidate, prior))

    def test_expected_outcome_description_change_is_structurally_reported(self) -> None:
        prior = valid_spec()
        candidate = replace(
            prior,
            expected_outcome=replace(
                prior.expected_outcome,
                description="The same ID with changed text",
            ),
            version=2,
        )

        self.assertIn("EXPECTED_OUTCOME_CHANGED", codes(candidate, prior))

    def test_initial_version_must_be_positive(self) -> None:
        self.assertIn("SPEC_VERSION_INVALID", codes(replace(valid_spec(), version=0)))

    def test_revised_version_must_increase(self) -> None:
        prior = valid_spec()

        self.assertIn("SPEC_VERSION_INVALID", codes(prior, prior))

    def test_criterion_must_reference_current_expected_outcome(self) -> None:
        criterion = replace(valid_spec().success_criteria[0], outcome_id="unknown")
        candidate = replace(valid_spec(), success_criteria=(criterion,))

        self.assertIn("CRITERION_OUTCOME_REF_INVALID", codes(candidate))

    def test_execution_spec_is_immutable(self) -> None:
        spec = valid_spec()

        with self.assertRaises(FrozenInstanceError):
            spec.version = 2  # type: ignore[misc]

    def test_participating_constraint_requires_hard_kind_mechanism_and_condition(self) -> None:
        base = Constraint(
            kind=ConstraintKind.HARD,
            statement="Runtime boundary is enforced",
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
        invalid = (
            replace(base, kind=ConstraintKind.SOFT),
            replace(base, proof_mechanism=None),
            replace(base, observable_condition=None),
        )

        for constraint in invalid:
            with self.subTest(constraint=constraint):
                candidate = replace(valid_spec(), constraints=(constraint,))
                self.assertIn("CRITICAL_CONSTRAINT_INVALID", codes(candidate))


if __name__ == "__main__":
    unittest.main()
