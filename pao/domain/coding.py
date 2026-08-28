from dataclasses import dataclass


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
