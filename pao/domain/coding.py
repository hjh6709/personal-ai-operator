from dataclasses import dataclass
from enum import Enum
from pathlib import Path


class CodingFailureCode(Enum):
    REPOSITORY_MISSING = "repository_missing"
    NOT_GIT_REPOSITORY = "not_git_repository"
    REPOSITORY_SYMLINK = "repository_symlink"
    UNBORN_HEAD = "unborn_head"
    SOURCE_DIRTY = "source_dirty"
    WORKTREE_CREATE_FAILED = "worktree_create_failed"
    TEST_TIMEOUT = "test_timeout"
    CLEANUP_FAILED = "cleanup_failed"


@dataclass(frozen=True)
class RepositorySnapshot:
    root: Path
    head: str
    status: str
    tree_digest: str


@dataclass(frozen=True)
class WorkingState:
    root: Path
    source_repo: Path
    base_revision: str


@dataclass(frozen=True)
class WorktreeCleanup:
    succeeded: bool
    retained_path: str | None
    message: str


@dataclass(frozen=True)
class RepositoryFile:
    relative_path: str
    sha256: str
    content: str


@dataclass(frozen=True)
class CodeChange:
    relative_path: str
    base_sha256: str | None
    replacement_text: str
