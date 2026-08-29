import hashlib
from pathlib import Path

from pao.adapters.git._local import run_git
from pao.domain.coding import CodingFailureCode, RepositorySnapshot


class RepositoryRejected(ValueError):
    def __init__(self, code: CodingFailureCode, message: str) -> None:
        super().__init__(message)
        self.code = code


def inspect_repository(path: Path) -> RepositorySnapshot:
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

    root_result = run_git(candidate, ("rev-parse", "--show-toplevel"))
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

    head_result = run_git(root, ("rev-parse", "--verify", "HEAD"))
    if head_result.returncode != 0:
        raise RepositoryRejected(
            CodingFailureCode.UNBORN_HEAD,
            "repository has no committed HEAD",
        )
    status_result = run_git(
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
