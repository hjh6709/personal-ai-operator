import hashlib
from collections.abc import Callable
from pathlib import Path, PurePosixPath
from uuid import uuid4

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


class RepositoryContextReadCapability:
    def __init__(
        self,
        trusted_root: Path,
        trusted_relative_paths: tuple[str, ...],
        *,
        max_total_bytes: int,
        clock: Clock,
        reader: Callable[[Path], bytes] | None = None,
    ) -> None:
        if max_total_bytes <= 0:
            raise ValueError("repository context byte bound must be positive")
        self._trusted_root = trusted_root.resolve()
        self._trusted_relative_paths = tuple(
            _validate_relative_path(item) for item in trusted_relative_paths
        )
        self._max_total_bytes = max_total_bytes
        self._clock = clock
        self._reader = reader or (lambda path: path.read_bytes())

    def describe_effect(self, request: CapabilityRequest) -> EffectDescription:
        self._validate_request(request)
        return EffectDescription(
            operation="filesystem.repository_context_read",
            target=str(self._trusted_root),
            category=EffectCategory.OBSERVE,
            reversibility=Reversibility.REVERSIBLE,
            externality=Externality.WORKING_STATE,
            sensitive_data=False,
            resource_cost=ResourceCost(1.0),
            payload_digest="fixed-trusted-path-set",
            target_identity_digest=None,
            paid_cost_class=PaidCostClass.ZERO_PAID,
        )

    def _execute(self, request: CapabilityRequest) -> CapabilityReceipt:
        self._validate_request(request)
        files: list[dict[str, str | int]] = []
        total_bytes = 0
        artifacts: list[str] = []
        for relative_path in self._trusted_relative_paths:
            target = self._validated_target(relative_path)
            remaining = self._max_total_bytes - total_bytes
            if target.stat().st_size > remaining:
                raise ValueError("repository context exceeds aggregate byte bound")
            content_bytes = self._reader(target)
            if len(content_bytes) > remaining:
                raise ValueError("repository context exceeds aggregate byte bound")
            try:
                content = content_bytes.decode("utf-8")
            except UnicodeDecodeError as error:
                raise ValueError("repository context must be UTF-8 text") from error
            digest = hashlib.sha256(content_bytes).hexdigest()
            total_bytes += len(content_bytes)
            files.append(
                {
                    "relative_path": relative_path,
                    "sha256": digest,
                    "size_bytes": len(content_bytes),
                    "content": content,
                }
            )
            artifacts.append(f"sha256:{digest}")
        observed_at = self._clock.now()
        return CapabilityReceipt(
            "",
            False,
            Observation(
                id=f"observation-{uuid4()}",
                execution_id="",
                source=SourceRef(
                    locator=f"repository-context://{self._trusted_root}",
                    authority="REPOSITORY_CONTEXT",
                    retrieved_at=observed_at,
                ),
                observed_at=observed_at,
                facts={"files": files, "total_bytes": total_bytes},
                artifact_refs=tuple(artifacts),
            ),
        )

    def _validate_request(self, request: CapabilityRequest) -> None:
        if request.operation != "filesystem.repository_context_read":
            raise ValueError(
                "request operation must be filesystem.repository_context_read"
            )
        if Path(request.target).resolve() != self._trusted_root:
            raise ValueError("request cannot replace the trusted repository root")
        if request.payload:
            raise ValueError("repository context read payload must be empty")

    def _validated_target(self, relative_path: str) -> Path:
        target = self._trusted_root / relative_path
        current = self._trusted_root
        for component in PurePosixPath(relative_path).parts:
            current = current / component
            if current.is_symlink():
                raise PermissionError("repository context path contains a symlink")
        resolved = target.resolve()
        if not resolved.is_relative_to(self._trusted_root):
            raise PermissionError("repository context path escapes trusted root")
        if not resolved.is_file():
            raise FileNotFoundError(resolved)
        return resolved


def _validate_relative_path(value: str) -> str:
    candidate = PurePosixPath(value)
    if not value or candidate.is_absolute() or ".." in candidate.parts:
        raise ValueError("repository context path must be normalized and relative")
    return candidate.as_posix()
