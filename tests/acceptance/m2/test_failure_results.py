import importlib
import unittest
from pathlib import Path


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
        _contract("Task 10", "pao.core.change_proposal", "malformed proposal is FAILED + UNVERIFIED")

    def test_cleanup_failure_is_failed_violated(self) -> None:
        _contract("Task 9", "pao.adapters.git.worktree", "cleanup failure is FAILED + VIOLATED and retained path is reported")

    def test_original_tree_mutation_is_failed_violated(self) -> None:
        _contract("Task 12", "pao.workflows.coding", "original-tree mutation is FAILED + VIOLATED")


if __name__ == "__main__":
    unittest.main()
