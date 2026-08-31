import tempfile
import unittest
from pathlib import Path

import pao.workflows.coding as coding
from pao.domain.status import ExecutionStatus, VerificationStatus
from tests.support.coding_fixture import run_fixture


class VerifiedCodingAcceptanceTest(unittest.TestCase):
    def test_scripted_fixture_completes_verified(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            runs = tuple(
                run_fixture("scripted", Path(directory), f"scripted-{trial}")
                for trial in range(3)
            )

        self.assertTrue(
            all(
                run.result.execution_status is ExecutionStatus.COMPLETED
                and run.result.verification_status is VerificationStatus.VERIFIED
                and run.source_preserved
                and run.worktree_removed
                and run.registration_removed
                for run in runs
            )
        )

    def test_selected_worker_fixture_completes_verified(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            runs = tuple(
                run_fixture("worker", Path(directory), f"worker-{trial}")
                for trial in range(3)
            )

        self.assertTrue(
            all(
                run.result.execution_status is ExecutionStatus.COMPLETED
                and run.result.verification_status is VerificationStatus.VERIFIED
                and run.source_preserved
                and run.worktree_removed
                and run.registration_removed
                for run in runs
            )
        )
        self.assertTrue(
            all(
                sum(
                    event.event_type == "worker.proposal_received"
                    for event in run.events
                )
                == 1
                for run in runs
            )
        )

    def test_verified_result_has_outcome_and_runtime_constraint_evidence_links(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            run = run_fixture("scripted", Path(directory), "six-evidence")

        self.assertEqual(8, len(run.result.evidence_refs))
        self.assertEqual(8, len(set(run.result.evidence_refs)))
        self.assertEqual(run.result.evidence_refs, run.result.result_card.evidence_trace)
        self.assertTrue(
            {"test.executed", "diff.observed", "worktree.cleaned"}.issubset(
                event.event_type for event in run.events
            )
        )

    def test_verified_surface_exposes_no_later_git_or_external_effect(self) -> None:
        forbidden = {
            "promote_working_tree",
            "create_commit",
            "push_ref",
            "create_pull_request",
            "deploy_artifact",
        }

        self.assertTrue(forbidden.isdisjoint(vars(coding)))


if __name__ == "__main__":
    unittest.main()
