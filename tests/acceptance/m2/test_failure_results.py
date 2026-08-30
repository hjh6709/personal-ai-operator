import importlib
import hashlib
import json
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

from pao.adapters.git.repository import inspect_repository
from pao.adapters.git.worktree import (
    GitWorktreeCapability,
    WorktreePreparationError,
    cleanup_failure_result,
    worktree_preparation_failure_result,
)
from pao.adapters.shell.bounded_process import BoundedProcessRunner
from pao.adapters.shell.test_runner import TrustedTestCommand, run_trusted_test
from pao.adapters.worker.constrained import (
    ConstrainedCodingWorker,
    ProposalSourceUnavailable,
)
from pao.core.change_proposal import evaluate_worker_output
from pao.core.effect_broker import EffectBroker
from pao.domain.authority import AuthorityContext, UserGrant
from pao.domain.coding import RepositoryFile
from pao.domain.effect import CapabilityRequest
from pao.domain.status import ExecutionStatus, VerificationStatus
from tests.support.coding_fixture import run_fixture
from tests.support.git_fixture import failing_login_repository


def _contract(owner: str, module: str, requirement: str) -> None:
    importlib.import_module(module)
    raise AssertionError(f"{owner} must satisfy: {requirement}")


class CodingFailureResultAcceptanceTest(unittest.TestCase):
    def test_worktree_creation_failure_is_failed_unverified(self) -> None:
        with failing_login_repository() as repository:
            snapshot = inspect_repository(repository)
            destination = repository.parent / "failed-worktree"

            def fail_add(_repository, args, **_kwargs):
                return subprocess.CompletedProcess(args, 1, "", "fixture failure")

            capability = GitWorktreeCapability(
                snapshot,
                destination,
                git_command=fail_add,
            )
            request = _worktree_request(snapshot.root, destination, snapshot.head)
            broker = EffectBroker.with_capabilities(
                {"git.worktree.create": capability}
            )
            try:
                broker.invoke(
                    "git.worktree.create",
                    request,
                    _worktree_authority(capability, request),
                )
            except WorktreePreparationError as error:
                result = worktree_preparation_failure_result(str(error))
            else:
                self.fail("fixture worktree preparation unexpectedly succeeded")

        self.assertEqual(ExecutionStatus.FAILED, result.execution_status)
        self.assertEqual(VerificationStatus.UNVERIFIED, result.verification_status)

    def test_worker_unavailable_is_failed_unverified(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            marker = Path(directory) / "protected-effect-marker"
            attempt = ConstrainedCodingWorker(
                _UnavailableWorkerSource(),
                timeout_seconds=1.0,
            ).propose("fix login", "login.py: current source")
            marker_exists = marker.exists()

        self.assertIsNone(attempt.proposal)
        self.assertEqual(ExecutionStatus.FAILED, attempt.failure.execution_status)
        self.assertEqual(
            VerificationStatus.UNVERIFIED,
            attempt.failure.verification_status,
        )
        self.assertEqual((), attempt.failure.evidence_refs)
        self.assertFalse(marker_exists)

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
        with tempfile.TemporaryDirectory() as directory:
            run = run_fixture("no_change", Path(directory), "no-change")

        self.assertEqual(ExecutionStatus.COMPLETED, run.result.execution_status)
        self.assertEqual(
            VerificationStatus.VIOLATED,
            run.result.verification_status,
        )
        self.assertTrue(run.source_preserved)
        self.assertTrue(run.worktree_removed)

    def test_targeted_failure_is_completed_violated(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            run = run_fixture(
                "targeted_failure",
                Path(directory),
                "targeted-failure",
            )

        self.assertEqual(ExecutionStatus.COMPLETED, run.result.execution_status)
        self.assertEqual(
            VerificationStatus.VIOLATED,
            run.result.verification_status,
        )
        self.assertTrue(run.source_preserved)
        self.assertTrue(run.worktree_removed)

    def test_regression_failure_is_completed_violated(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            run = run_fixture(
                "regression_failure",
                Path(directory),
                "regression-failure",
            )

        self.assertEqual(ExecutionStatus.COMPLETED, run.result.execution_status)
        self.assertEqual(
            VerificationStatus.VIOLATED,
            run.result.verification_status,
        )
        self.assertTrue(run.source_preserved)
        self.assertTrue(run.worktree_removed)

    def test_test_timeout_is_failed_unverified(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            result = run_trusted_test(
                TrustedTestCommand(
                    "timeout",
                    ("python3", "-c", "import time; time.sleep(5)"),
                    0.05,
                    1024,
                ),
                root,
                BoundedProcessRunner(root),
            )
        self.assertEqual(ExecutionStatus.FAILED, result.execution_status)
        self.assertEqual(VerificationStatus.UNVERIFIED, result.verification_status)

    def test_worker_timeout_is_failed_unverified(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            marker = Path(directory) / "protected-effect-marker"
            attempt = ConstrainedCodingWorker(
                _SlowWorkerSource(),
                timeout_seconds=0.01,
            ).propose("fix login", "login.py: current source")
            time.sleep(0.08)
            marker_exists = marker.exists()

        self.assertIsNone(attempt.proposal)
        self.assertEqual(ExecutionStatus.FAILED, attempt.failure.execution_status)
        self.assertEqual(
            VerificationStatus.UNVERIFIED,
            attempt.failure.verification_status,
        )
        self.assertEqual((), attempt.failure.evidence_refs)
        self.assertFalse(marker_exists)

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
        with failing_login_repository() as repository:
            snapshot = inspect_repository(repository)
            destination = repository.parent / "retained-worktree"

            def fail_cleanup(_repository, args, **_kwargs):
                if args[:2] == ("worktree", "add"):
                    destination.mkdir()
                    return subprocess.CompletedProcess(args, 0, "", "")
                return subprocess.CompletedProcess(args, 1, "", "fixture cleanup failure")

            capability = GitWorktreeCapability(
                snapshot,
                destination,
                git_command=fail_cleanup,
            )
            request = _worktree_request(snapshot.root, destination, snapshot.head)
            broker = EffectBroker.with_capabilities(
                {"git.worktree.create": capability}
            )
            broker.invoke(
                "git.worktree.create",
                request,
                _worktree_authority(capability, request),
            )
            cleanup = capability.cleanup()
            result = cleanup_failure_result(cleanup)

        self.assertEqual(ExecutionStatus.FAILED, result.execution_status)
        self.assertEqual(VerificationStatus.VIOLATED, result.verification_status)
        self.assertIn(str(destination), result.result_card.impact)

    def test_original_tree_mutation_is_failed_violated(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            run = run_fixture(
                "original_mutation",
                Path(directory),
                "original-mutation",
            )

        self.assertEqual(ExecutionStatus.FAILED, run.result.execution_status)
        self.assertEqual(
            VerificationStatus.VIOLATED,
            run.result.verification_status,
        )
        self.assertFalse(run.source_preserved)
        self.assertTrue(run.worktree_removed)


def _worktree_request(
    source: Path,
    destination: Path,
    head: str,
) -> CapabilityRequest:
    return CapabilityRequest(
        "git.worktree.create",
        str(destination),
        {
            "source_root": str(source),
            "base_revision": head,
            "task_digest": "fixture-task",
            "consequences_digest": "create-and-clean-disposable-worktree",
        },
    )


def _worktree_authority(
    capability: GitWorktreeCapability,
    request: CapabilityRequest,
) -> AuthorityContext:
    effect = capability.describe_effect(request)
    grant = UserGrant(
        effect.operation,
        effect.target,
        effect.payload_digest,
        effect.account,
        effect.consequences_digest,
    )
    return AuthorityContext("m2-task9", (grant,), (), None)


class _UnavailableWorkerSource:
    def generate(self, task_context: str, repository_context: str) -> str:
        raise ProposalSourceUnavailable("fixture provider is offline")


class _SlowWorkerSource:
    def generate(self, task_context: str, repository_context: str) -> str:
        time.sleep(0.05)
        return (
            '{"candidate_spec":null,"proposed_steps":[],"capability_requests":['
            '{"operation":"filesystem.write","target":"login.py","payload":'
            '{"content":"late output","base_sha256":"'
            + "0" * 64
            + '"}}]}'
        )


if __name__ == "__main__":
    unittest.main()
