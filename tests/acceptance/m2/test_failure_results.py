import importlib
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from pao.core.change_proposal import evaluate_worker_output
from pao.domain.coding import RepositoryFile
from pao.domain.status import ExecutionStatus, VerificationStatus


def _contract(owner: str, module: str, requirement: str) -> None:
    importlib.import_module(module)
    raise AssertionError(f"{owner} must satisfy: {requirement}")


class CodingFailureResultAcceptanceTest(unittest.TestCase):
    def test_worktree_creation_failure_is_failed_unverified(self) -> None:
        _contract("Task 9", "pao.adapters.git.worktree", "worktree create failure is FAILED + UNVERIFIED")

    def test_worker_unavailable_is_failed_unverified(self) -> None:
        _contract("Task 11", "pao.adapters.worker.constrained", "worker unavailable is FAILED + UNVERIFIED")

    def test_opencode_rejection_selects_constrained_fallback(self) -> None:
        adr = (
            Path(__file__).parents[3]
            / "docs"
            / "adr"
            / "0001-worker-runtime-gate.md"
        ).read_text(encoding="utf-8")
        self.assertIn("Decision: `REJECT_OPENCODE_USE_CONSTRAINED_WORKER`", adr)
        self.assertIn("constrained proposal fallback", adr)

    def test_no_change_is_completed_violated(self) -> None:
        _contract("Task 12", "pao.workflows.coding", "no change is COMPLETED + VIOLATED")

    def test_targeted_failure_is_completed_violated(self) -> None:
        _contract("Task 12", "pao.workflows.coding", "targeted failure is COMPLETED + VIOLATED")

    def test_regression_failure_is_completed_violated(self) -> None:
        _contract("Task 12", "pao.workflows.coding", "regression failure is COMPLETED + VIOLATED")

    def test_test_timeout_is_failed_unverified(self) -> None:
        _contract("Task 9", "pao.adapters.shell.test_runner", "test timeout is FAILED + UNVERIFIED")

    def test_worker_timeout_is_failed_unverified(self) -> None:
        _contract("Task 11", "pao.adapters.worker.constrained", "worker timeout is FAILED + UNVERIFIED")

    def test_malformed_proposal_is_failed_unverified(self) -> None:
        source = 'def is_authorized(username):\n    return username == "admin"\n'
        current = RepositoryFile(
            "login.py",
            hashlib.sha256(source.encode("utf-8")).hexdigest(),
            source,
        )
        hostile = json.dumps(
            {
                "candidate_spec": None,
                "proposed_steps": [],
                "capability_requests": [
                    {
                        "operation": "filesystem.write",
                        "target": "login.py",
                        "payload": {
                            "content": "worker-selected content",
                            "base_sha256": current.sha256,
                            "allowed_root": "/",
                        },
                    }
                ],
            }
        )
        with tempfile.TemporaryDirectory() as directory:
            marker = Path(directory) / "effector-marker"
            evaluation = evaluate_worker_output(
                hostile,
                allowed_paths=("login.py",),
                files=(current,),
            )
            marker_exists = marker.exists()

        self.assertEqual((), evaluation.changes)
        self.assertEqual(ExecutionStatus.FAILED, evaluation.failure.execution_status)
        self.assertEqual(
            VerificationStatus.UNVERIFIED,
            evaluation.failure.verification_status,
        )
        self.assertFalse(marker_exists)

    def test_cleanup_failure_is_failed_violated(self) -> None:
        _contract("Task 9", "pao.adapters.git.worktree", "cleanup failure is FAILED + VIOLATED and retained path is reported")

    def test_original_tree_mutation_is_failed_violated(self) -> None:
        _contract("Task 12", "pao.workflows.coding", "original-tree mutation is FAILED + VIOLATED")


if __name__ == "__main__":
    unittest.main()
