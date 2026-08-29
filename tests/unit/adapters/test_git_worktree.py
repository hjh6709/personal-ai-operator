import subprocess
import tempfile
import unittest
from pathlib import Path

from pao.adapters.git.repository import inspect_repository
from pao.adapters.git.worktree import (
    GitWorktreeCapability,
    cleanup_failure_result,
    worktree_preparation_failure_result,
)
from pao.core.effect_broker import EffectBroker
from pao.domain.authority import AuthorityContext, UserGrant
from pao.domain.effect import CapabilityRequest
from pao.domain.status import ExecutionStatus, VerificationStatus
from tests.support.git_fixture import failing_login_repository


def authority(*grants: UserGrant) -> AuthorityContext:
    return AuthorityContext("m2-worktree", tuple(grants), (), None)


def request(destination: Path, source: Path, head: str) -> CapabilityRequest:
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


class GitWorktreeCapabilityTest(unittest.TestCase):
    def test_policy_denial_prevents_worktree_creation(self) -> None:
        with failing_login_repository() as repository:
            snapshot = inspect_repository(repository)
            destination = repository.parent / "denied-worktree"
            capability = GitWorktreeCapability(snapshot, destination)
            broker = EffectBroker.with_capabilities(
                {"git.worktree.create": capability}
            )

            receipt = broker.invoke(
                "git.worktree.create",
                request(destination, repository, snapshot.head),
                authority(),
            )

            self.assertFalse(receipt.committed)
            self.assertFalse(destination.exists())
            self.assertEqual(0, capability.invocation_count)

    def test_allowed_worktree_is_detached_bound_and_cleaned_without_source_change(self) -> None:
        with failing_login_repository() as repository:
            source_before = inspect_repository(repository)
            destination = repository.parent / "operator-worktree"
            capability = GitWorktreeCapability(source_before, destination)
            proposed = request(destination, repository, source_before.head)
            effect = capability.describe_effect(proposed)
            grant = UserGrant(
                effect.operation,
                effect.target,
                effect.payload_digest,
                effect.account,
                effect.consequences_digest,
            )
            broker = EffectBroker.with_capabilities(
                {"git.worktree.create": capability}
            )

            receipt = broker.invoke(
                "git.worktree.create",
                proposed,
                authority(grant),
            )
            cleanup = capability.cleanup()
            source_after = inspect_repository(repository)

            self.assertTrue(receipt.committed)
            self.assertTrue(cleanup.succeeded)
            self.assertFalse(destination.exists())
            self.assertEqual(source_before, source_after)
            self.assertEqual(source_before.head, receipt.observation.facts["base_revision"])

    def test_request_cannot_replace_operator_selected_destination(self) -> None:
        with failing_login_repository() as repository:
            snapshot = inspect_repository(repository)
            destination = repository.parent / "trusted-worktree"
            other = repository.parent / "caller-worktree"
            capability = GitWorktreeCapability(snapshot, destination)

            with self.assertRaises(ValueError):
                capability.describe_effect(request(other, repository, snapshot.head))

            self.assertFalse(other.exists())

    def test_cleanup_failure_is_explicit_and_retains_only_recorded_path(self) -> None:
        with failing_login_repository() as repository:
            snapshot = inspect_repository(repository)
            destination = repository.parent / "retained-worktree"

            def failing_git(_repository, args, **_kwargs):
                if args[:2] == ("worktree", "add"):
                    destination.mkdir()
                    return subprocess.CompletedProcess(args, 0, "", "")
                return subprocess.CompletedProcess(args, 1, "", "cleanup failed")

            capability = GitWorktreeCapability(
                snapshot,
                destination,
                git_command=failing_git,
            )
            proposed = request(destination, repository, snapshot.head)
            effect = capability.describe_effect(proposed)
            grant = UserGrant(
                effect.operation,
                effect.target,
                effect.payload_digest,
                effect.account,
                effect.consequences_digest,
            )
            broker = EffectBroker.with_capabilities(
                {"git.worktree.create": capability}
            )
            broker.invoke(
                "git.worktree.create",
                proposed,
                authority(grant),
            )
            cleanup = capability.cleanup()
            result = cleanup_failure_result(cleanup)

            self.assertFalse(cleanup.succeeded)
            self.assertEqual(str(destination), cleanup.retained_path)
            self.assertEqual(ExecutionStatus.FAILED, result.execution_status)
            self.assertEqual(VerificationStatus.VIOLATED, result.verification_status)
            self.assertTrue(destination.exists())

    def test_preparation_failure_is_failed_unverified(self) -> None:
        result = worktree_preparation_failure_result("git worktree add failed")

        self.assertEqual(ExecutionStatus.FAILED, result.execution_status)
        self.assertEqual(VerificationStatus.UNVERIFIED, result.verification_status)
        self.assertEqual((), result.evidence_refs)


if __name__ == "__main__":
    unittest.main()
