import hashlib
import os
import tempfile
from pathlib import Path
from typing import Callable
from uuid import uuid4

from pao.domain.effect import (
    CapabilityReceipt,
    CapabilityRequest,
    EffectCategory,
    EffectDescription,
    Externality,
    ResourceCost,
    Reversibility,
)
from pao.domain.observation import Observation, SourceRef
from pao.ports.clock import Clock


class MutationDenied(PermissionError):
    pass


class ControlledFileWriter:
    def __init__(
        self,
        *,
        trusted_targets: tuple[Path, ...],
        trusted_roots: tuple[Path, ...],
        clock: Clock,
        readback: Callable[[Path], bytes] | None = None,
    ) -> None:
        self._trusted_targets = tuple(path.resolve() for path in trusted_targets)
        self._trusted_roots_raw = tuple(
            _absolute_without_resolving(path) for path in trusted_roots
        )
        self._trusted_roots = tuple(path.resolve() for path in trusted_roots)
        self._clock = clock
        self._readback = readback or (lambda path: path.read_bytes())

    def describe_effect(self, request: CapabilityRequest) -> EffectDescription:
        content, _, account, consequences_digest = _material_fields(request)
        canonical_target = Path(request.target).resolve()
        return EffectDescription(
            operation="filesystem.write",
            target=str(canonical_target),
            category=EffectCategory.MUTATE,
            reversibility=Reversibility.REVERSIBLE,
            externality=Externality.WORKING_STATE,
            sensitive_data=False,
            resource_cost=ResourceCost(1.0),
            payload_digest=_sha256(content.encode("utf-8")),
            target_identity_digest=_sha256(str(canonical_target).encode("utf-8")),
            account=account,
            consequences_digest=consequences_digest,
        )

    def _execute(self, request: CapabilityRequest) -> CapabilityReceipt:
        content, request_root, _, _ = _material_fields(request)
        canonical_target, canonical_parent = self._validate_target(
            request.target,
            request_root,
        )
        descriptor, temporary_name = tempfile.mkstemp(
            dir=canonical_parent,
            prefix=".pao-write-",
        )
        temporary_path = Path(temporary_name)
        try:
            with os.fdopen(descriptor, "wb") as temporary_file:
                temporary_file.write(content.encode("utf-8"))
                temporary_file.flush()
                os.fsync(temporary_file.fileno())

            refreshed_target, refreshed_parent = self._validate_target(
                request.target,
                request_root,
            )
            if (
                refreshed_target != canonical_target
                or refreshed_parent != canonical_parent
            ):
                raise MutationDenied("denied: canonical target changed before replace")
            os.replace(temporary_path, canonical_target)

            observed_at = self._clock.now()
            observed_content = self._readback(canonical_target)
            observed_digest = _sha256(observed_content)
            observation = Observation(
                id=f"observation-{uuid4()}",
                execution_id="",
                source=SourceRef(
                    locator=f"local://{canonical_target}",
                    authority="LOCAL_FILESYSTEM",
                    retrieved_at=observed_at,
                ),
                observed_at=observed_at,
                facts={
                    "canonical_path": str(canonical_target),
                    "exists": canonical_target.exists(),
                    "content_sha256": observed_digest,
                    "size_bytes": len(observed_content),
                },
                artifact_refs=(f"sha256:{observed_digest}",),
            )
            return CapabilityReceipt(
                invocation_id="",
                committed=True,
                observation=observation,
            )
        finally:
            if temporary_path.exists():
                temporary_path.unlink()

    def _validate_target(
        self,
        target: str,
        request_root: Path,
    ) -> tuple[Path, Path]:
        raw_target = _absolute_without_resolving(Path(target))
        raw_request_root = _absolute_without_resolving(request_root)
        _reject_managed_symlink_components(
            raw_target,
            raw_request_root,
            self._trusted_roots_raw,
        )

        canonical_target = raw_target.resolve()
        canonical_parent = raw_target.parent.resolve()
        canonical_request_root = raw_request_root.resolve()
        if canonical_target not in self._trusted_targets:
            raise MutationDenied("denied: target is outside trusted scope")
        if self._trusted_roots and not _inside_any(
            canonical_target,
            self._trusted_roots,
        ):
            raise MutationDenied("denied: target is outside trusted scope")
        if not _inside(canonical_target, canonical_request_root):
            raise MutationDenied("denied: target is outside narrowed request scope")
        if not canonical_parent.is_dir():
            raise MutationDenied("denied: canonical target parent is not a directory")
        if canonical_target.exists() and not canonical_target.is_file():
            raise MutationDenied("denied: target is not a regular file")
        return canonical_target, canonical_parent


def _material_fields(
    request: CapabilityRequest,
) -> tuple[str, Path, str | None, str]:
    content = request.payload.get("content")
    allowed_root = request.payload.get("allowed_root")
    account = request.payload.get("account")
    consequences_digest = request.payload.get("consequences_digest")
    if not isinstance(content, str):
        raise ValueError("content must be text")
    if not isinstance(allowed_root, str) or not allowed_root:
        raise ValueError("allowed_root must be a non-empty path")
    if account is not None and not isinstance(account, str):
        raise ValueError("account must be text or null")
    if not isinstance(consequences_digest, str) or not consequences_digest:
        raise ValueError("consequences_digest must be non-empty text")
    return content, Path(allowed_root), account, consequences_digest


def _absolute_without_resolving(path: Path) -> Path:
    return path if path.is_absolute() else Path.cwd() / path


def _reject_managed_symlink_components(
    target: Path,
    request_root: Path,
    trusted_roots: tuple[Path, ...],
) -> None:
    candidate_roots = tuple(
        root
        for root in (request_root, *trusted_roots)
        if target == root or target.is_relative_to(root)
    )
    if not candidate_roots:
        return
    inspection_root = max(candidate_roots, key=lambda root: len(root.parts))
    if inspection_root.is_symlink():
        raise MutationDenied(
            f"denied: existing symlink component: {inspection_root}"
        )
    current = inspection_root
    for component in target.relative_to(inspection_root).parts:
        current /= component
        if current.is_symlink():
            raise MutationDenied(f"denied: existing symlink component: {current}")


def _inside(path: Path, root: Path) -> bool:
    return path == root or path.is_relative_to(root)


def _inside_any(path: Path, roots: tuple[Path, ...]) -> bool:
    return any(_inside(path, root) for root in roots)


def _sha256(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()
