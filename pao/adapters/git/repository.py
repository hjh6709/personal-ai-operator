import hashlib
from pathlib import Path
from typing import Callable
from uuid import uuid4

from pao.adapters.git._local import run_git
from pao.domain.coding import CodingFailureCode, RepositorySnapshot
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
from pao.ports.clock import Clock


class RepositoryRejected(ValueError):
    def __init__(self, code: CodingFailureCode, message: str) -> None:
        super().__init__(message)
        self.code = code


def inspect_repository(
    path: Path,
    *,
    git_command: Callable = run_git,
) -> RepositorySnapshot:
    candidate = path.absolute()
    if _has_symlink_component(candidate):
        raise RepositoryRejected(
            CodingFailureCode.REPOSITORY_SYMLINK,
            "repository path contains a symlink component",
        )
    if not candidate.exists():
        raise RepositoryRejected(
            CodingFailureCode.REPOSITORY_MISSING,
            "repository path does not exist",
        )
    if not candidate.is_dir():
        raise RepositoryRejected(
            CodingFailureCode.NOT_GIT_REPOSITORY,
            "repository path is not a directory",
        )

    root_result = git_command(candidate, ("rev-parse", "--show-toplevel"))
    if root_result.returncode != 0:
        raise RepositoryRejected(
            CodingFailureCode.NOT_GIT_REPOSITORY,
            "path is not a Git repository",
        )
    root = Path(root_result.stdout.strip()).resolve()
    if root != candidate.resolve():
        raise RepositoryRejected(
            CodingFailureCode.NOT_GIT_REPOSITORY,
            "path is not the repository root",
        )

    head_result = git_command(root, ("rev-parse", "--verify", "HEAD"))
    if head_result.returncode != 0:
        raise RepositoryRejected(
            CodingFailureCode.UNBORN_HEAD,
            "repository has no committed HEAD",
        )
    status_result = git_command(
        root,
        ("status", "--porcelain=v1", "--untracked-files=all"),
    )
    if status_result.returncode != 0:
        raise RepositoryRejected(
            CodingFailureCode.NOT_GIT_REPOSITORY,
            "repository status could not be observed",
        )
    status = status_result.stdout.rstrip("\n")
    if status:
        raise RepositoryRejected(
            CodingFailureCode.SOURCE_DIRTY,
            "repository contains tracked or untracked changes",
        )
    return RepositorySnapshot(
        root=root,
        head=head_result.stdout.strip(),
        status=status,
        tree_digest=_regular_tree_digest(root),
    )


class GitRepositoryInspectionCapability:
    def __init__(
        self,
        trusted_root: Path,
        clock: Clock,
        *,
        git_command: Callable = run_git,
    ) -> None:
        self._trusted_root = trusted_root.absolute()
        self._clock = clock
        self._git_command = git_command

    def describe_effect(self, request: CapabilityRequest) -> EffectDescription:
        self._validate_request(request)
        return EffectDescription(
            operation="git.repository.inspect",
            target=str(self._trusted_root),
            category=EffectCategory.OBSERVE,
            reversibility=Reversibility.REVERSIBLE,
            externality=Externality.USER_SYSTEM,
            sensitive_data=False,
            resource_cost=ResourceCost(1.0),
            payload_digest="empty-payload",
            target_identity_digest=None,
            paid_cost_class=PaidCostClass.ZERO_PAID,
        )

    def _execute(self, request: CapabilityRequest) -> CapabilityReceipt:
        self._validate_request(request)
        snapshot = inspect_repository(
            self._trusted_root,
            git_command=self._git_command,
        )
        observed_at = self._clock.now()
        observation = Observation(
            id=f"observation-{uuid4()}",
            execution_id="",
            source=SourceRef(
                locator=f"git-repository://{snapshot.root}",
                authority="GIT_REPOSITORY",
                retrieved_at=observed_at,
            ),
            observed_at=observed_at,
            facts={
                "root": str(snapshot.root),
                "head": snapshot.head,
                "status": snapshot.status,
                "tree_digest": snapshot.tree_digest,
            },
            artifact_refs=(
                f"git:{snapshot.head}",
                f"tree-sha256:{snapshot.tree_digest}",
            ),
        )
        return CapabilityReceipt("", False, observation)

    def _validate_request(self, request: CapabilityRequest) -> None:
        if request.operation != "git.repository.inspect":
            raise ValueError("request operation must be git.repository.inspect")
        if Path(request.target).absolute() != self._trusted_root:
            raise ValueError("request cannot replace the trusted repository root")
        if request.payload:
            raise ValueError("repository inspection payload must be empty")


def _has_symlink_component(path: Path) -> bool:
    return any(
        component.parent != Path("/") and component.is_symlink()
        for component in (path, *path.parents)
    )


def _regular_tree_digest(root: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(root.rglob("*")):
        if ".git" in path.parts or not path.is_file() or path.is_symlink():
            continue
        relative = path.relative_to(root).as_posix().encode("utf-8")
        content = path.read_bytes()
        digest.update(len(relative).to_bytes(8, "big"))
        digest.update(relative)
        digest.update(len(content).to_bytes(8, "big"))
        digest.update(content)
    return digest.hexdigest()
