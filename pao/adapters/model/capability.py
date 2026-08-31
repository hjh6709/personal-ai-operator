import hashlib
from datetime import datetime, timezone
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
from pao.ports.model_provider import (
    ModelProvider,
    ModelProviderTimeout,
    ModelProviderUnavailable,
    ModelRequest,
)


class ModelGenerateCapability:
    def __init__(
        self,
        provider: ModelProvider,
        *,
        account: str,
        paid_cost_class: PaidCostClass | None,
    ) -> None:
        self._provider = provider
        self._account = account
        self._paid_cost_class = paid_cost_class
        self._attempt = 0

    def request_for(self, request: ModelRequest) -> CapabilityRequest:
        return CapabilityRequest(
            "model.generate",
            f"provider://{self._provider.provider_id}",
            {
                "task_context": request.task_context,
                "repository_context": request.repository_context,
            },
        )

    def describe_effect(self, request: CapabilityRequest) -> EffectDescription:
        model_request = self._validate_request(request)
        return EffectDescription(
            operation="model.generate",
            target=f"provider://{self._provider.provider_id}",
            category=EffectCategory.OBSERVE,
            reversibility=Reversibility.REVERSIBLE,
            externality=Externality.EXTERNAL_SYSTEM,
            sensitive_data=False,
            resource_cost=ResourceCost(1.0),
            payload_digest=_request_digest(model_request),
            target_identity_digest=None,
            account=self._account,
            consequences_digest="bounded-model-generation",
            paid_cost_class=self._paid_cost_class,
        )

    def _execute(self, request: CapabilityRequest) -> CapabilityReceipt:
        model_request = self._validate_request(request)
        self._attempt += 1
        facts: dict[str, str | int] = {
            "provider_id": self._provider.provider_id,
            "provider_version": self._provider.provider_version,
            "attempt": self._attempt,
        }
        try:
            output = self._provider.generate(model_request)
        except ModelProviderTimeout:
            facts["status"] = "timeout"
        except ModelProviderUnavailable:
            facts["status"] = "unavailable"
        else:
            if not isinstance(output, str):
                facts["status"] = "malformed"
            else:
                facts["status"] = "completed"
                facts["output_text"] = output
        observed_at = datetime.now(timezone.utc)
        observation = Observation(
            id=f"observation-{uuid4()}",
            execution_id="",
            source=SourceRef(
                locator=f"provider://{self._provider.provider_id}",
                authority="MODEL_PROVIDER",
                retrieved_at=observed_at,
            ),
            observed_at=observed_at,
            facts=facts,
            artifact_refs=(),
        )
        return CapabilityReceipt("", False, observation)

    def _validate_request(self, request: CapabilityRequest) -> ModelRequest:
        if request.operation != "model.generate":
            raise ValueError("request operation must be model.generate")
        if request.target != f"provider://{self._provider.provider_id}":
            raise ValueError("request target must match the registered provider")
        if set(request.payload) != {"task_context", "repository_context"}:
            raise ValueError("model request payload has unsupported fields")
        task_context = request.payload["task_context"]
        repository_context = request.payload["repository_context"]
        if not isinstance(task_context, str) or not isinstance(repository_context, str):
            raise ValueError("model request contexts must be text")
        return ModelRequest(task_context, repository_context)


def _request_digest(request: ModelRequest) -> str:
    return hashlib.sha256(
        f"{request.task_context}\0{request.repository_context}".encode("utf-8")
    ).hexdigest()
