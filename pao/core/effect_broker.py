from dataclasses import replace

from pao.core.policy import PolicyGate, RulePolicyGate
from pao.domain.authority import AuthorityContext
from pao.domain.effect import (
    CapabilityReceipt,
    CapabilityRequest,
    EffectRequest,
    PolicyDecision,
    PolicyOutcome,
)
from pao.ports.capability import Capability


class EffectBroker:
    def __init__(
        self,
        capabilities: dict[str, Capability],
        policy_gate: PolicyGate,
    ) -> None:
        self._capabilities = dict(capabilities)
        self._policy_gate = policy_gate
        self._decisions: list[PolicyDecision] = []
        self._invocation_sequence = 0

    @classmethod
    def with_capabilities(
        cls,
        capabilities: dict[str, Capability],
        *,
        policy_gate: PolicyGate | None = None,
    ) -> "EffectBroker":
        return cls(capabilities, policy_gate or RulePolicyGate())

    def invoke(
        self,
        capability_id: str,
        request: CapabilityRequest,
        authority: AuthorityContext,
    ) -> CapabilityReceipt:
        capability = self._capabilities[capability_id]
        if request.operation != capability_id:
            raise ValueError("request operation must match the registered capability ID")
        self._invocation_sequence += 1
        invocation_id = f"{authority.execution_id}:{self._invocation_sequence}"
        description = capability.describe_effect(request)
        if description.operation != capability_id:
            raise ValueError("capability description must match its registry ID")
        effect = EffectRequest(
            invocation_id=invocation_id,
            execution_id=authority.execution_id,
            description=description,
        )
        decision = self._policy_gate.decide(effect, authority)
        self._decisions.append(decision)
        if decision.outcome is not PolicyOutcome.ALLOW:
            return CapabilityReceipt(
                invocation_id=invocation_id,
                committed=False,
                observation=None,
            )
        receipt = capability._execute(request)
        observation = (
            None
            if receipt.observation is None
            else replace(receipt.observation, execution_id=authority.execution_id)
        )
        return replace(
            receipt,
            invocation_id=invocation_id,
            observation=observation,
        )
