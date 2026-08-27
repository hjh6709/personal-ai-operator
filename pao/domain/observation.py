from dataclasses import dataclass
from datetime import datetime
from typing import Mapping

from pao.domain.criteria import JsonValue


@dataclass(frozen=True)
class SourceRef:
    locator: str
    authority: str
    retrieved_at: datetime


@dataclass(frozen=True)
class Observation:
    id: str
    execution_id: str
    source: SourceRef
    observed_at: datetime
    facts: Mapping[str, JsonValue]
    artifact_refs: tuple[str, ...]


@dataclass(frozen=True)
class FilesystemFacts:
    canonical_path: str
    exists: bool


@dataclass(frozen=True)
class TestFacts:
    exit_code: int
    passed: int
    failed: int


def normalize_filesystem_facts(raw: Mapping[str, object]) -> FilesystemFacts:
    canonical_path = raw.get("canonical_path")
    exists = raw.get("exists")
    if not isinstance(canonical_path, str) or not canonical_path:
        raise ValueError("canonical_path must be a non-empty string")
    if type(exists) is not bool:
        raise ValueError("exists must be a boolean")
    return FilesystemFacts(canonical_path=canonical_path, exists=exists)


def normalize_test_facts(raw: Mapping[str, object]) -> TestFacts:
    values = tuple(raw.get(key) for key in ("exit_code", "passed", "failed"))
    if any(type(value) is not int for value in values):
        raise ValueError("test facts must be integers")
    exit_code, passed, failed = values
    if passed < 0 or failed < 0:
        raise ValueError("test counts cannot be negative")
    return TestFacts(exit_code=exit_code, passed=passed, failed=failed)
