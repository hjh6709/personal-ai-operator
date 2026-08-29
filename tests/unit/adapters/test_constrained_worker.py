import tempfile
import threading
import time
import unittest
from pathlib import Path

from pao.adapters.worker.constrained import (
    ConstrainedCodingWorker,
    ProposalSourceUnavailable,
)
from pao.domain.status import ExecutionStatus, VerificationStatus


class UnavailableProposalSource:
    def generate(self, task_context: str, repository_context: str) -> str:
        raise ProposalSourceUnavailable("fixture provider is offline")


class SlowProposalSource:
    def __init__(self) -> None:
        self.completed = threading.Event()

    def generate(self, task_context: str, repository_context: str) -> str:
        time.sleep(0.05)
        self.completed.set()
        return (
            '{"candidate_spec":null,"proposed_steps":[],"capability_requests":['
            '{"operation":"filesystem.write","target":"source.py","payload":'
            '{"content":"replacement\\n","base_sha256":"'
            + "0" * 64
            + '"}}]}'
        )


class ConstrainedCodingWorkerTest(unittest.TestCase):
    def test_unavailable_source_returns_failed_unverified_without_side_effects(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source.py"
            working = root / "working.py"
            source.write_text("source\n", encoding="utf-8")
            working.write_text("working\n", encoding="utf-8")

            attempt = ConstrainedCodingWorker(
                UnavailableProposalSource(),
                timeout_seconds=1.0,
            ).propose("fix login", "source.py: source")

            source_after = source.read_text(encoding="utf-8")
            working_after = working.read_text(encoding="utf-8")

        self.assertIsNone(attempt.proposal)
        self.assertIsNotNone(attempt.failure)
        self.assertEqual(ExecutionStatus.FAILED, attempt.failure.execution_status)
        self.assertEqual(
            VerificationStatus.UNVERIFIED,
            attempt.failure.verification_status,
        )
        self.assertEqual((), attempt.failure.evidence_refs)
        self.assertEqual("source\n", source_after)
        self.assertEqual("working\n", working_after)

    def test_timeout_discards_output_that_arrives_after_the_deadline(self) -> None:
        source = SlowProposalSource()

        attempt = ConstrainedCodingWorker(
            source,
            timeout_seconds=0.01,
        ).propose("fix login", "source.py: source")
        source_completed = source.completed.wait(1.0)

        self.assertTrue(source_completed)
        self.assertIsNone(attempt.proposal)
        self.assertIsNotNone(attempt.failure)
        self.assertEqual(ExecutionStatus.FAILED, attempt.failure.execution_status)
        self.assertEqual(
            VerificationStatus.UNVERIFIED,
            attempt.failure.verification_status,
        )
        self.assertEqual((), attempt.failure.evidence_refs)
        self.assertIn("timed out", attempt.failure.result_card.reason.lower())


if __name__ == "__main__":
    unittest.main()
