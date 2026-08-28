from typing import Protocol

from pao.domain.effect import CapabilityReceipt, CapabilityRequest, EffectDescription


class Capability(Protocol):
    def describe_effect(self, request: CapabilityRequest) -> EffectDescription: ...

    def _execute(self, request: CapabilityRequest) -> CapabilityReceipt: ...
