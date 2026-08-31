import tempfile
import unittest
from pathlib import Path

from pao.adapters.shell.bounded_process import BoundedProcessRunner
from pao.adapters.shell.test_runner import (
    TrustedTestCapability,
    TrustedTestCommand,
    run_trusted_test,
)
from pao.core.effect_broker import EffectBroker
from pao.core.policy import RulePolicyGate
from pao.domain.authority import AuthorityContext, ProjectPolicy
from pao.domain.effect import CapabilityRequest
from pao.domain.status import ExecutionStatus, VerificationStatus
from pao.ports.clock import SystemClock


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

    def test_output_overflow_is_failed_unverified_not_timeout(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            result = run_trusted_test(
                TrustedTestCommand(
                    id="output-overflow-fixture",
                    argv=(
                        "python3",
                        "-c",
                        "import os,time;os.write(1,b'x'*65536);time.sleep(2)",
                    ),
                    wall_seconds=1.0,
                    max_output_bytes=128,
                ),
                root,
                BoundedProcessRunner(root),
            )

        self.assertEqual(ExecutionStatus.FAILED, result.execution_status)
        self.assertEqual(VerificationStatus.UNVERIFIED, result.verification_status)
        self.assertIn("output bound", result.result_card.reason.lower())
        self.assertNotIn("timed out", result.result_card.reason.lower())

    def test_overflow_observation_records_process_group_termination(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            command = TrustedTestCommand(
                id="observed-overflow",
                argv=(
                    "python3",
                    "-c",
                    "import os,time;os.write(1,b'x'*65536);time.sleep(2)",
                ),
                wall_seconds=1.0,
                max_output_bytes=128,
            )
            capability = TrustedTestCapability(
                command,
                root,
                BoundedProcessRunner(root),
                SystemClock(),
            )
            receipt = EffectBroker.with_capabilities(
                {"shell.test": capability},
                policy_gate=RulePolicyGate(trusted_working_state_roots=(root,)),
            ).invoke(
                "shell.test",
                CapabilityRequest("shell.test", str(root), {"command_id": command.id}),
                AuthorityContext(
                    "observed-overflow",
                    (),
                    ("test-policy",),
                    ProjectPolicy(
                        filesystem_roots=(str(root),),
                        allowed_working_state_operations=("shell.test",),
                    ),
                ),
            )

        self.assertFalse(receipt.observation.facts["timed_out"])
        self.assertTrue(receipt.observation.facts["output_truncated"])
        self.assertTrue(receipt.observation.facts["descendants_terminated"])


if __name__ == "__main__":
    unittest.main()
