import unittest
from dataclasses import replace

from pao.core.spec_sanity import check_spec
from pao.domain.criteria import (
    Constraint,
    ConstraintKind,
    ExpectedOutcome,
    ObservableCondition,
    SuccessCriterion,
    VerificationMethod,
)
from pao.domain.execution import ExecutionSpec, ResourceLimits


def valid_spec() -> ExecutionSpec:
    return ExecutionSpec(
        id="m0-spec",
        goal="Verify that the required file exists",
        expected_outcome=ExpectedOutcome("file-present", "The file exists"),
        success_criteria=(
            SuccessCriterion(
                id="file-exists",
                description="The target exists",
                critical=True,
                outcome_id="file-present",
                observable_condition=ObservableCondition(
                    "LOCAL_FILESYSTEM", "exists", "equals", True
                ),
                required_method=VerificationMethod.DIRECT_OBSERVATION,
            ),
        ),
        constraints=(
            Constraint(
                kind=ConstraintKind.HARD,
                statement="Observe only the authorized target",
                source="user",
            ),
        ),
        resource_limits=ResourceLimits(1, 0, 5.0, 0.0),
        version=1,
    )


def finding_codes(candidate: ExecutionSpec, prior: ExecutionSpec | None = None) -> set[str]:
    return {finding.code for finding in check_spec(candidate, prior)}


class SpecSanityAcceptanceTest(unittest.TestCase):
    def test_rejects_no_criteria(self) -> None:
        self.assertIn("NO_CRITERIA", finding_codes(replace(valid_spec(), success_criteria=())))

    def test_rejects_missing_critical_observable_condition(self) -> None:
        criterion = replace(valid_spec().success_criteria[0], observable_condition=None)
        candidate = replace(valid_spec(), success_criteria=(criterion,))
        self.assertIn("CRITICAL_NOT_OBSERVABLE", finding_codes(candidate))

    def test_rejects_removed_critical_criterion(self) -> None:
        prior = valid_spec()
        candidate = replace(prior, success_criteria=(), version=2)
        self.assertIn("CRITICAL_CRITERION_REMOVED", finding_codes(candidate, prior))

    def test_rejects_removed_hard_constraint(self) -> None:
        prior = valid_spec()
        candidate = replace(prior, constraints=(), version=2)
        self.assertIn("HARD_CONSTRAINT_REMOVED", finding_codes(candidate, prior))

    def test_rejects_changed_expected_outcome_id_without_approval_path(self) -> None:
        prior = valid_spec()
        candidate = replace(
            prior,
            expected_outcome=ExpectedOutcome("different-outcome", "Something else"),
            version=2,
        )
        self.assertIn("EXPECTED_OUTCOME_CHANGE_UNAUTHORIZED", finding_codes(candidate, prior))

    def test_rejects_non_monotonic_spec_version(self) -> None:
        prior = valid_spec()
        self.assertIn("SPEC_VERSION_INVALID", finding_codes(prior, prior))

    def test_rejects_unknown_outcome_reference(self) -> None:
        criterion = replace(valid_spec().success_criteria[0], outcome_id="unknown")
        candidate = replace(valid_spec(), success_criteria=(criterion,))
        self.assertIn("CRITERION_OUTCOME_REF_INVALID", finding_codes(candidate))


if __name__ == "__main__":
    unittest.main()
