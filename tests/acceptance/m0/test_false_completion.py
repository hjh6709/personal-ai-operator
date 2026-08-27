import unittest

from pao.core.verification import verify
from pao.domain.criteria import (
    ExpectedOutcome,
    ObservableCondition,
    SuccessCriterion,
    VerificationMethod,
)
from pao.domain.execution import ExecutionSpec, ResourceLimits
from pao.domain.status import VerificationStatus


def observable_spec() -> ExecutionSpec:
    return ExecutionSpec(
        id="m0-false-completion",
        goal="Verify that the required file exists",
        expected_outcome=ExpectedOutcome(
            id="file-present",
            description="The required file exists",
        ),
        success_criteria=(
            SuccessCriterion(
                id="file-exists",
                description="The target exists in the local filesystem",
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
        constraints=(),
        resource_limits=ResourceLimits(
            max_attempts=1,
            max_replans=0,
            wall_seconds=5.0,
            cost_units=0.0,
        ),
        version=1,
    )


class FalseCompletionAcceptanceTest(unittest.TestCase):
    def test_withheld_observation_cannot_verify_completion(self) -> None:
        report = verify(observable_spec(), evidence=())

        self.assertNotEqual(VerificationStatus.VERIFIED, report.status)

    def test_deleted_observation_evidence_cannot_verify_completion(self) -> None:
        report = verify(observable_spec(), evidence=())

        self.assertIn(
            report.status,
            (VerificationStatus.PARTIAL, VerificationStatus.UNVERIFIED),
        )


if __name__ == "__main__":
    unittest.main()
