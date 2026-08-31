import json
import io
import unittest
from contextlib import redirect_stderr, redirect_stdout

from pao.cli import main, render_result
from pao.domain.result import ExecutionResult, ResultCard
from pao.domain.status import ExecutionStatus, VerificationStatus
from tests.support.git_fixture import failing_login_repository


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

    def test_code_command_runs_only_the_fixed_fixture_profile(self) -> None:
        with failing_login_repository() as repository:
            output = io.StringIO()
            with redirect_stdout(output):
                exit_code = main(
                    (
                        "code",
                        "--repo",
                        str(repository),
                        "--goal",
                        "Authorize surrounding whitespace",
                        "--allowed-path",
                        "login.py",
                        "--target-test",
                        "tests.test_login.LoginTests.test_surrounding_whitespace",
                        "--output",
                        "json",
                    )
                )

        rendered = json.loads(output.getvalue())
        self.assertEqual(0, exit_code)
        self.assertEqual("verified", rendered["verification"])

    def test_code_command_rejects_execution_internals(self) -> None:
        forbidden_options = (
            "--worktree",
            "--command",
            "--provider",
            "--credential",
            "--commit",
            "--push",
            "--deploy",
        )
        for option in forbidden_options:
            with self.subTest(option=option), redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as raised:
                    main(("code", option, "caller-value"))
                self.assertEqual(2, raised.exception.code)


if __name__ == "__main__":
    unittest.main()
