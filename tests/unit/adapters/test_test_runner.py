import tempfile
import unittest
from pathlib import Path

from pao.adapters.shell.bounded_process import BoundedProcessRunner
from pao.adapters.shell.test_runner import TrustedTestCommand, run_trusted_test
from pao.domain.status import ExecutionStatus, VerificationStatus


class TrustedTestRunnerTest(unittest.TestCase):
    def test_timeout_is_failed_unverified(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            result = run_trusted_test(
                TrustedTestCommand(
                    id="timeout-fixture",
                    argv=("python3", "-c", "import time; time.sleep(5)"),
                    wall_seconds=0.05,
                    max_output_bytes=1024,
                ),
                root,
                BoundedProcessRunner(root),
            )

        self.assertEqual(ExecutionStatus.FAILED, result.execution_status)
        self.assertEqual(VerificationStatus.UNVERIFIED, result.verification_status)
        self.assertIn("timed out", result.result_card.reason.lower())
        self.assertEqual((), result.evidence_refs)


if __name__ == "__main__":
    unittest.main()
