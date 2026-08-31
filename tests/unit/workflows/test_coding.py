import hashlib
import inspect
import tempfile
import unittest
from pathlib import Path

import pao.workflows.coding as coding
from pao.adapters.git.repository import inspect_repository
from pao.adapters.shell.test_runner import TrustedTestCommand
from pao.domain.authority import AuthorityContext, ProjectPolicy, UserGrant
from pao.domain.coding import CodeChange
from pao.domain.status import ExecutionStatus, VerificationStatus
from pao.workflows.coding import CodingTask, run_coding, run_verified_coding
from tests.support.coding_fixture import run_fixture
from tests.support.git_fixture import failing_login_repository


REPLACEMENT = (
    "def is_authorized(username: str) -> bool:\n"
    '    return username.strip() == "admin"\n'
)
APPROVED_CODING_EVENTS = {
    "repository.inspected",
    "worktree.created",
    "worker.started",
    "worker.proposal_received",
    "change.applied",
    "test.executed",
    "diff.observed",
    "original_tree.observed",
    "coding.verification_result",
    "worktree.cleaned",
}


def digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


class CodingWorkflowTest(unittest.TestCase):
    def test_worker_audit_uses_only_bounded_release_contract_events(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            run = run_fixture("worker", Path(directory), "release-audit")

        event_types = tuple(event.event_type for event in run.events)
        self.assertEqual(
            (
                "repository.inspected",
                "worktree.created",
                "test.executed",
                "worker.started",
                "worker.proposal_received",
                "change.applied",
                "test.executed",
                "test.executed",
                "diff.observed",
                "original_tree.observed",
                "coding.verification_result",
                "worktree.cleaned",
            ),
            event_types,
        )
        self.assertTrue(set(event_types).issubset(APPROVED_CODING_EVENTS))
        self.assertEqual(
            tuple(range(1, len(run.events) + 1)),
            tuple(event.sequence for event in run.events),
        )
        worker = next(
            event for event in run.events if event.event_type == "worker.started"
        )
        self.assertEqual("fixture", worker.payload["provider_id"])
        self.assertEqual("1", worker.payload["provider_version"])
        self.assertEqual(1, worker.payload["attempt"])
        self.assertTrue(worker.payload["policy_decision_ref"])
        protected_events = tuple(
            event
            for event in run.events
            if event.event_type
            in {
                "repository.inspected",
                "worktree.created",
                "worker.started",
                "change.applied",
                "test.executed",
                "diff.observed",
                "original_tree.observed",
            }
        )
        self.assertTrue(
            all(event.payload.get("policy_decision_ref") for event in protected_events)
        )
        serialized = repr(run.events)
        for forbidden in (
            "def is_authorized",
            REPLACEMENT,
            "candidate_spec",
            "private_model_reasoning",
            "credential",
            "stdout\":",
            "stderr\":",
        ):
            self.assertNotIn(forbidden, serialized)
        self.assertEqual(
            list(run.result.evidence_refs),
            run.events[-2].payload["evidence_refs"],
        )
        self.assertEqual(
            run.snapshot.verification_status.value,
            run.events[-2].payload["verification_status"],
        )

    def test_trusted_entrypoint_accepts_intent_not_execution_authority(self) -> None:
        parameters = inspect.signature(run_verified_coding).parameters
        forbidden = {
            "worktree",
            "authority",
            "project_policy",
            "provider",
            "worker",
            "capabilities",
            "credential",
            "argv",
            "command",
            "promotion",
            "commit",
            "push",
            "pull_request",
            "deploy",
        }

        self.assertEqual(
            {"goal", "repository", "allowed_paths", "target_test"},
            set(parameters),
        )
        self.assertTrue(forbidden.isdisjoint(parameters))

    def test_trusted_fixture_entrypoint_composes_verified_zero_paid_run(self) -> None:
        with failing_login_repository() as repository:
            result = run_verified_coding(
                "Authorize admin usernames with surrounding whitespace",
                repository,
                ("login.py",),
                "tests.test_login.LoginTests.test_surrounding_whitespace",
            )

        self.assertEqual(ExecutionStatus.COMPLETED, result.execution_status)
        self.assertEqual(VerificationStatus.VERIFIED, result.verification_status)
        self.assertEqual(8, len(result.evidence_refs))
        self.assertEqual(result.evidence_refs, result.result_card.evidence_trace)

    def test_scripted_change_is_verified_in_disposable_worktree(self) -> None:
        with failing_login_repository() as repository:
            source_before = inspect_repository(repository)
            current = (repository / "login.py").read_text(encoding="utf-8")
            worktree = repository.parent / "coding-worktree"
            with tempfile.TemporaryDirectory() as artifacts:
                task = CodingTask(
                    goal="Authorize admin usernames with surrounding whitespace",
                    repository=repository,
                    worktree=worktree,
                    allowed_paths=("login.py",),
                    expected_path="login.py",
                    expected_content_sha256=digest(REPLACEMENT),
                    authority=AuthorityContext(
                        execution_id="m2-scripted-workflow",
                        current_user_grants=(
                            UserGrant(
                                "git.repository.inspect",
                                str(repository),
                                None,
                                None,
                                None,
                            ),
                            UserGrant(
                                "git.worktree.create",
                                str(worktree),
                                "m2-coding-task",
                                None,
                                "create-and-clean-disposable-worktree",
                            ),
                            UserGrant(
                                "filesystem.repository_context_read",
                                str(worktree),
                                None,
                                None,
                                None,
                            ),
                        ),
                        project_policy_refs=("m2-working-state",),
                        project_policy=ProjectPolicy(
                            filesystem_roots=(str(repository.parent),),
                            allowed_working_state_operations=(
                                "filesystem.read",
                                "filesystem.write",
                                "shell.test",
                                "git.diff",
                            ),
                        ),
                    ),
                    targeted_test=TrustedTestCommand(
                        "targeted-whitespace",
                        (
                            "python3",
                            "-B",
                            "-m",
                            "unittest",
                            "tests.test_login.LoginTests.test_surrounding_whitespace",
                        ),
                        5.0,
                        16_384,
                    ),
                    regression_test=TrustedTestCommand(
                        "login-regression",
                        (
                            "python3",
                            "-B",
                            "-m",
                            "unittest",
                            "tests.test_login.LoginTests.test_exact_admin_remains_authorized",
                            "tests.test_login.LoginTests.test_non_admin_remains_rejected",
                        ),
                        5.0,
                        16_384,
                    ),
                    event_database=Path(artifacts) / "events.sqlite3",
                    scripted_changes=(
                        CodeChange("login.py", digest(current), REPLACEMENT),
                    ),
                )

                result = run_coding(task)

            source_after = inspect_repository(repository)

        self.assertEqual(ExecutionStatus.COMPLETED, result.execution_status)
        self.assertEqual(VerificationStatus.VERIFIED, result.verification_status)
        self.assertEqual(8, len(result.evidence_refs))
        self.assertEqual(source_before, source_after)
        self.assertFalse(worktree.exists())

    def test_audit_orders_policy_before_effects_and_saves_final_snapshot(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            run = run_fixture("scripted", Path(directory), "audit-order")

        event_types = tuple(event.event_type for event in run.events)
        self.assertTrue(set(event_types).issubset(APPROVED_CODING_EVENTS))
        protected = tuple(
            event
            for event in run.events
            if event.event_type
            in {
                "repository.inspected",
                "worktree.created",
                "change.applied",
                "test.executed",
                "diff.observed",
                "original_tree.observed",
            }
        )
        self.assertTrue(
            all(event.payload.get("policy_decision_ref") for event in protected)
        )
        self.assertNotIn(REPLACEMENT, repr(run.events))
        verification = next(
            event
            for event in run.events
            if event.event_type == "coding.verification_result"
        )
        self.assertEqual(
            list(run.result.evidence_refs),
            verification.payload["evidence_refs"],
        )
        self.assertEqual(ExecutionStatus.COMPLETED, run.snapshot.execution_status)
        self.assertEqual(VerificationStatus.VERIFIED, run.snapshot.verification_status)

    def test_final_readback_rejects_stale_write_receipt_after_tests_mutate_file(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            run = run_fixture(
                "post_test_mutation",
                Path(directory),
                "post-test-mutation",
            )

        self.assertEqual(ExecutionStatus.COMPLETED, run.result.execution_status)
        self.assertEqual(VerificationStatus.VIOLATED, run.result.verification_status)
        self.assertTrue(run.source_preserved)
        self.assertTrue(run.worktree_removed)

    def test_passing_reproduction_blocks_mutation_without_completion_claim(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            run = run_fixture(
                "reproduction_passes",
                Path(directory),
                "passing-reproduction",
            )

        self.assertEqual(ExecutionStatus.FAILED, run.result.execution_status)
        self.assertEqual(VerificationStatus.UNVERIFIED, run.result.verification_status)
        self.assertFalse(
            any(event.event_type == "change.applied" for event in run.events)
        )
        self.assertTrue(run.source_preserved)
        self.assertTrue(run.worktree_removed)

    def test_post_change_timeout_is_unverified_not_a_criterion_violation(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            run = run_fixture(
                "post_change_timeout",
                Path(directory),
                "post-change-timeout",
            )

        self.assertEqual(ExecutionStatus.FAILED, run.result.execution_status)
        self.assertEqual(VerificationStatus.UNVERIFIED, run.result.verification_status)
        self.assertTrue(run.source_preserved)
        self.assertTrue(run.worktree_removed)

    def test_final_readback_covers_every_intended_changed_file(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            run = run_fixture(
                "secondary_change_mutation",
                Path(directory),
                "secondary-change-mutation",
            )

        self.assertEqual(ExecutionStatus.COMPLETED, run.result.execution_status)
        self.assertEqual(VerificationStatus.VIOLATED, run.result.verification_status)
        verification = next(
            event
            for event in run.events
            if event.event_type == "coding.verification_result"
        )
        self.assertEqual(
            ["login.py", "tests/__init__.py"],
            verification.payload["readback_paths"],
        )
        self.assertTrue(run.source_preserved)
        self.assertTrue(run.worktree_removed)

    def test_worktree_preparation_failure_is_finalized_without_deleting_caller_path(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            run = run_fixture(
                "worktree_preparation_failure",
                Path(directory),
                "worktree-preparation-failure",
            )

        self.assertEqual(ExecutionStatus.FAILED, run.result.execution_status)
        self.assertEqual(VerificationStatus.UNVERIFIED, run.result.verification_status)
        self.assertFalse(run.worktree_removed)
        self.assertEqual(ExecutionStatus.FAILED, run.snapshot.execution_status)
        self.assertEqual("worktree.cleaned", run.events[-1].event_type)
        self.assertEqual("coding.verification_result", run.events[-2].event_type)

    def test_model_generation_is_policy_gated_and_fixture_classified(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            run = run_fixture("worker", Path(directory), "brokered-model")

        model_event = next(
            event for event in run.events if event.event_type == "worker.started"
        )
        self.assertTrue(model_event.payload["policy_decision_ref"])
        self.assertEqual("fixture", model_event.payload["provider_id"])
        self.assertNotIn("output_text", model_event.payload)

    def test_normal_coding_module_has_no_openai_adapter_reachability(self) -> None:
        imported_modules = {
            getattr(value, "__module__", "")
            for value in vars(coding).values()
        }

        self.assertNotIn("pao.adapters.model.openai_responses", imported_modules)


if __name__ == "__main__":
    unittest.main()
