import unittest

from pao.core.result_presenter import present_result
from pao.domain.criteria import Constraint, ConstraintKind
from pao.domain.evidence import (
    ConstraintVerification,
    CriterionVerification,
    VerificationReport,
)
from pao.domain.status import ExecutionStatus, VerificationStatus


def report(
    status: VerificationStatus,
    *,
    criterion_status: VerificationStatus | None = None,
    evidence_ids: tuple[str, ...] = (),
    constraint_status: VerificationStatus | None = None,
) -> VerificationReport:
    criteria = ()
    if criterion_status is not None:
        criteria = (
            CriterionVerification(
                criterion_id="critical-file-exists",
                status=criterion_status,
                evidence_ids=evidence_ids,
            ),
        )
    constraints = ()
    if constraint_status is not None:
        constraints = (
            ConstraintVerification(
                constraint=Constraint(
                    ConstraintKind.HARD,
                    "Zero paid cost is preserved",
                    "user",
                ),
                status=constraint_status,
                evidence_ids=("constraint-evidence",),
            ),
        )
    return VerificationReport(
        status=status,
        criteria=criteria,
        unresolved_uncertainty=(),
        constraints=constraints,
    )


class ResultPresenterTest(unittest.TestCase):
    def test_completed_verified_is_presented_as_verified(self) -> None:
        card = present_result(
            ExecutionStatus.COMPLETED,
            report(VerificationStatus.VERIFIED),
        )

        self.assertEqual("Completed and verified", card.result)

    def test_completed_partial_is_explicitly_partial(self) -> None:
        card = present_result(
            ExecutionStatus.COMPLETED,
            report(
                VerificationStatus.PARTIAL,
                criterion_status=VerificationStatus.UNVERIFIED,
            ),
        )

        self.assertIn("partially verified", card.result.lower())

    def test_completed_unverified_never_uses_unqualified_success_wording(self) -> None:
        card = present_result(
            ExecutionStatus.COMPLETED,
            report(VerificationStatus.UNVERIFIED),
        )
        wording = " ".join(
            value
            for value in (
                card.result,
                card.reason,
                card.verification,
                card.impact,
                card.next_action or "",
            )
        ).lower()

        self.assertIn("unverified", wording)
        self.assertNotIn("success", wording)
        self.assertNotIn("succeeded", wording)

    def test_violated_result_names_failed_critical_criterion(self) -> None:
        card = present_result(
            ExecutionStatus.COMPLETED,
            report(
                VerificationStatus.VIOLATED,
                criterion_status=VerificationStatus.VIOLATED,
            ),
        )

        self.assertIn("critical-file-exists", card.reason)
        self.assertNotIn("success", card.result.lower())

    def test_violated_result_names_failed_runtime_constraint(self) -> None:
        card = present_result(
            ExecutionStatus.COMPLETED,
            report(
                VerificationStatus.VIOLATED,
                constraint_status=VerificationStatus.VIOLATED,
            ),
        )

        self.assertIn("Zero paid cost is preserved", card.reason)
        self.assertNotIn("success", card.result.lower())

    def test_waiting_result_requests_user_decision(self) -> None:
        card = present_result(
            ExecutionStatus.WAITING,
            report(VerificationStatus.NOT_CHECKED),
        )

        self.assertEqual("User decision required", card.result)

    def test_failed_result_does_not_claim_completion(self) -> None:
        card = present_result(
            ExecutionStatus.FAILED,
            report(VerificationStatus.UNVERIFIED),
        )

        self.assertEqual("Could not complete", card.result)

    def test_default_card_exposes_required_summary_fields_without_trace(self) -> None:
        card = present_result(
            ExecutionStatus.COMPLETED,
            report(VerificationStatus.VERIFIED),
        )

        self.assertTrue(card.result)
        self.assertTrue(card.reason)
        self.assertEqual("verified", card.verification)
        self.assertTrue(card.impact)
        self.assertEqual((), card.evidence_trace)

    def test_detail_flag_exposes_bounded_evidence_trace(self) -> None:
        evidence_ids = tuple(f"evidence-{index}" for index in range(25))
        card = present_result(
            ExecutionStatus.COMPLETED,
            report(
                VerificationStatus.VERIFIED,
                criterion_status=VerificationStatus.VERIFIED,
                evidence_ids=evidence_ids,
            ),
            include_details=True,
        )

        self.assertEqual(evidence_ids[:20], card.evidence_trace)


if __name__ == "__main__":
    unittest.main()
