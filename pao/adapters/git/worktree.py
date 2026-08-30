import hashlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable
from uuid import uuid4

from pao.adapters.git._local import run_git
from pao.domain.coding import RepositorySnapshot, WorkingState, WorktreeCleanup
from pao.domain.effect import (
    CapabilityReceipt,
    CapabilityRequest,
    EffectCategory,
    EffectDescription,
    Externality,
    PaidCostClass,
    ResourceCost,
    Reversibility,
)
from pao.domain.observation import Observation, SourceRef
from pao.domain.result import ExecutionResult, ResultCard
from pao.domain.status import ExecutionStatus, VerificationStatus


_PAYLOAD_FIELDS = {
    "source_root",
    "base_revision",
    "task_digest",
    "consequences_digest",
}


class WorktreePreparationError(RuntimeError):
    pass


class GitWorktreeCapability:
    def __init__(
        self,
        source: RepositorySnapshot,
        destination: Path,
        *,
        git_command: Callable = run_git,
    ) -> None:
        self._source = source
        self._destination = destination.resolve()
        if self._destination == source.root or self._destination.is_relative_to(
            source.root
        ):
            raise ValueError("disposable worktree must be outside the source repository")
        self._git_command = git_command
        self._working_state: WorkingState | None = None
        self.invocation_count = 0

    def describe_effect(self, request: CapabilityRequest) -> EffectDescription:
        task_digest, consequences_digest = self._validate_request(request)
        return EffectDescription(
            operation="git.worktree.create",
            target=str(self._destination),
            category=EffectCategory.MUTATE,
            reversibility=Reversibility.COMPENSATABLE,
            externality=Externality.USER_SYSTEM,
            sensitive_data=False,
            resource_cost=ResourceCost(1.0),
            payload_digest=task_digest,
            target_identity_digest=_sha256(str(self._destination)),
            consequences_digest=consequences_digest,
            paid_cost_class=PaidCostClass.ZERO_PAID,
        )

    def _execute(self, request: CapabilityRequest) -> CapabilityReceipt:
        self._validate_request(request)
        self.invocation_count += 1
        if self._destination.exists():
            raise WorktreePreparationError(
                "disposable worktree destination already exists"
            )
        self._working_state = WorkingState(
            self._destination,
            self._source.root,
            self._source.head,
        )
        result = self._git_command(
            self._source.root,
            (
                "worktree",
                "add",
                "--detach",
                str(self._destination),
                self._source.head,
            ),
        )
        if result.returncode != 0:
            raise WorktreePreparationError(
                result.stderr.strip() or "git worktree add failed"
            )
        observed_at = datetime.now(timezone.utc)
        observation = Observation(
            id=f"observation-{uuid4()}",
            execution_id="",
            source=SourceRef(
                locator=f"git-worktree://{self._destination}",
                authority="GIT_WORKTREE",
                retrieved_at=observed_at,
            ),
            observed_at=observed_at,
            facts={
                "root": str(self._destination),
                "source_root": str(self._source.root),
                "base_revision": self._source.head,
                "detached": True,
            },
            artifact_refs=(f"git:{self._source.head}",),
        )
        return CapabilityReceipt("", True, observation)

    def cleanup(self) -> WorktreeCleanup:
        state = self._working_state
        if state is None:
            return WorktreeCleanup(True, None, "no worktree was created")
        result = self._git_command(
            state.source_repo,
            ("worktree", "remove", "--force", str(state.root)),
        )
        if result.returncode != 0:
            registered = self._git_command(
                state.source_repo,
                ("worktree", "list", "--porcelain"),
            )
            marker = f"worktree {state.root}"
            if (
                not state.root.exists()
                and registered.returncode == 0
                and marker not in registered.stdout.splitlines()
            ):
                self._working_state = None
                return WorktreeCleanup(
                    True,
                    None,
                    "no partial disposable worktree remained",
                )
            return WorktreeCleanup(
                False,
                str(state.root),
                result.stderr.strip() or "git worktree cleanup failed",
            )
        self._working_state = None
        return WorktreeCleanup(True, None, "disposable worktree removed")

    def _validate_request(self, request: CapabilityRequest) -> tuple[str, str]:
        if request.operation != "git.worktree.create":
            raise ValueError("request operation must be git.worktree.create")
        if Path(request.target).resolve() != self._destination:
            raise ValueError("request cannot replace the trusted worktree destination")
        if set(request.payload) != _PAYLOAD_FIELDS:
            raise ValueError("worktree request fields do not match the fixed schema")
        source_root = request.payload.get("source_root")
        base_revision = request.payload.get("base_revision")
        task_digest = request.payload.get("task_digest")
        consequences_digest = request.payload.get("consequences_digest")
        if source_root != str(self._source.root):
            raise ValueError("worktree request source does not match trusted repository")
        if base_revision != self._source.head:
            raise ValueError("worktree request base does not match observed HEAD")
        if not isinstance(task_digest, str) or not task_digest:
            raise ValueError("task digest must be non-empty text")
        if not isinstance(consequences_digest, str) or not consequences_digest:
            raise ValueError("consequences digest must be non-empty text")
        return task_digest, consequences_digest


def worktree_preparation_failure_result(message: str) -> ExecutionResult:
    return _failure_result(
        VerificationStatus.UNVERIFIED,
        f"Disposable worktree preparation failed: {message}.",
        "No disposable coding state was established.",
    )


def cleanup_failure_result(cleanup: WorktreeCleanup) -> ExecutionResult:
    retained = cleanup.retained_path or "unknown"
    return _failure_result(
        VerificationStatus.VIOLATED,
        f"Disposable worktree cleanup failed: {cleanup.message}.",
        f"Disposable state may remain at {retained}; the requested cleanup invariant is violated.",
    )


def _failure_result(
    verification: VerificationStatus,
    reason: str,
    impact: str,
) -> ExecutionResult:
    return ExecutionResult(
        execution_status=ExecutionStatus.FAILED,
        verification_status=verification,
        result_card=ResultCard(
            result="Could not complete disposable worktree lifecycle",
            reason=reason,
            verification=verification.value,
            impact=impact,
            next_action="Review the retained state and Git error before continuing.",
        ),
        evidence_refs=(),
    )


def _sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()
