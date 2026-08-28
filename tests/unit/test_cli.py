import json
import unittest

from pao.cli import render_result
from pao.domain.result import ExecutionResult, ResultCard
from pao.domain.status import ExecutionStatus, VerificationStatus


def execution_result() -> ExecutionResult:
    return ExecutionResult(
        execution_status=ExecutionStatus.COMPLETED,
        verification_status=VerificationStatus.VERIFIED,
        result_card=ResultCard(
            result="Completed and verified",
            reason="The current observation supports the critical criterion.",
            verification="verified",
            impact="The requested file exists.",
            next_action=None,
        ),
        evidence_refs=("evidence-1",),
    )


class CliResultSurfaceTest(unittest.TestCase):
    def test_text_surface_contains_required_result_fields(self) -> None:
        rendered = render_result(execution_result(), output_format="text")

        self.assertIn("Result: Completed and verified", rendered)
        self.assertIn("Reason:", rendered)
        self.assertIn("Verification: verified", rendered)
        self.assertIn("Impact:", rendered)
        self.assertIn("Next action: none", rendered)

    def test_json_surface_contains_required_result_fields(self) -> None:
        rendered = render_result(execution_result(), output_format="json")

        self.assertEqual(
            {
                "result": "Completed and verified",
                "reason": "The current observation supports the critical criterion.",
                "verification": "verified",
                "impact": "The requested file exists.",
                "next_action": None,
            },
            json.loads(rendered),
        )


if __name__ == "__main__":
    unittest.main()
