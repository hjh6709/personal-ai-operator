from pathlib import Path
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
