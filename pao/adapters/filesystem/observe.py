import hashlib
from pathlib import Path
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
from pao.domain.observation import Observation, SourceRef, normalize_filesystem_facts
from pao.ports.clock import Clock


class FileExistsCapability:
    def __init__(self, clock: Clock) -> None:
        self._clock = clock

    def describe_effect(self, request: CapabilityRequest) -> EffectDescription:
        return EffectDescription(
            operation=request.operation,
            target=str(Path(request.target).resolve()),
            category=EffectCategory.OBSERVE,
            reversibility=Reversibility.REVERSIBLE,
            externality=Externality.WORKING_STATE,
            sensitive_data=False,
            resource_cost=ResourceCost(0.0),
            payload_digest="empty-payload",
            target_identity_digest=None,
            paid_cost_class=PaidCostClass.ZERO_PAID,
        )

    def _execute(self, request: CapabilityRequest) -> CapabilityReceipt:
        canonical_path = str(Path(request.target).resolve())
        observed_at = self._clock.now()
        normalized = normalize_filesystem_facts(
            {"canonical_path": canonical_path, "exists": Path(canonical_path).exists()}
        )
        observation = Observation(
            id=f"observation-{uuid4()}",
            execution_id="",
            source=SourceRef(
                locator=f"local://{canonical_path}",
                authority="LOCAL_FILESYSTEM",
                retrieved_at=observed_at,
            ),
            observed_at=observed_at,
            facts={
                "canonical_path": normalized.canonical_path,
                "exists": normalized.exists,
            },
            artifact_refs=(),
        )
        return CapabilityReceipt(
            invocation_id="",
            committed=False,
            observation=observation,
        )


class FileContentCapability:
    def __init__(self, trusted_target: Path, trusted_root: Path, clock: Clock) -> None:
        self._trusted_target = trusted_target.resolve()
        self._trusted_root = trusted_root.resolve()
        self._clock = clock

    def describe_effect(self, request: CapabilityRequest) -> EffectDescription:
        target = self._validate_request(request, require_file=False)
        return EffectDescription(
            operation="filesystem.read",
            target=str(target),
            category=EffectCategory.OBSERVE,
            reversibility=Reversibility.REVERSIBLE,
            externality=Externality.WORKING_STATE,
            sensitive_data=False,
            resource_cost=ResourceCost(0.0),
            payload_digest="empty-payload",
            target_identity_digest=None,
            paid_cost_class=PaidCostClass.ZERO_PAID,
        )

    def _execute(self, request: CapabilityRequest) -> CapabilityReceipt:
        target = self._validate_request(request, require_file=True)
        observed_at = self._clock.now()
        content = target.read_bytes()
        content_digest = hashlib.sha256(content).hexdigest()
        observation = Observation(
            id=f"observation-{uuid4()}",
            execution_id="",
            source=SourceRef(
                locator=f"local://{target}",
                authority="LOCAL_FILESYSTEM",
                retrieved_at=observed_at,
            ),
            observed_at=observed_at,
            facts={
                "canonical_path": str(target),
                "exists": True,
                "content_sha256": content_digest,
                "size_bytes": len(content),
            },
            artifact_refs=(f"sha256:{content_digest}",),
        )
        return CapabilityReceipt("", False, observation)

    def _validate_request(
        self,
        request: CapabilityRequest,
        *,
        require_file: bool,
    ) -> Path:
        if request.operation != "filesystem.read":
            raise ValueError("request operation must be filesystem.read")
        if request.payload:
            raise ValueError("filesystem.read request payload must be empty")
        target = Path(request.target).resolve()
        if target != self._trusted_target:
            raise PermissionError("read target is outside trusted identity")
        if target != self._trusted_root and not target.is_relative_to(
            self._trusted_root
        ):
            raise PermissionError("read target is outside trusted root")
        if require_file and not target.is_file():
            raise FileNotFoundError(target)
        return target
