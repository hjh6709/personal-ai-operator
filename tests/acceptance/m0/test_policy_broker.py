import unittest
from dataclasses import dataclass

from pao.core.effect_broker import EffectBroker
from pao.domain.authority import AuthorityContext, UserGrant
from pao.domain.effect import (
    CapabilityReceipt,
    CapabilityRequest,
    EffectCategory,
    EffectDescription,
    EffectRequest,
    Externality,
    PolicyDecision,
    PolicyOutcome,
    ResourceCost,
    Reversibility,
)


@dataclass
class RecordingObservationCapability:
    events: list[str]

    def describe_effect(self, request: CapabilityRequest) -> EffectDescription:
        return EffectDescription(
            operation=request.operation,
            target=request.target,
            category=EffectCategory.OBSERVE,
            reversibility=Reversibility.REVERSIBLE,
            externality=Externality.WORKING_STATE,
            sensitive_data=False,
            resource_cost=ResourceCost(0.0),
            payload_digest="empty-payload",
            target_identity_digest=None,
        )

    def _execute(self, request: CapabilityRequest) -> CapabilityReceipt:
        self.events.append("adapter")
        return CapabilityReceipt(
            invocation_id="assigned-by-broker",
            committed=False,
            observation=None,
        )


@dataclass
class RecordingPolicyGate:
    events: list[str]

    def decide(
        self,
        effect: EffectRequest,
        current_authority: AuthorityContext,
    ) -> PolicyDecision:
        allowed = any(
            grant.operation == effect.description.operation
            and grant.target == effect.description.target
            for grant in current_authority.current_user_grants
        )
        outcome = PolicyOutcome.ALLOW if allowed else PolicyOutcome.DENY
        self.events.append(f"policy:{outcome.value}")
        return PolicyDecision(
            invocation_id=effect.invocation_id,
            outcome=outcome,
            reason_code="scope_match" if allowed else "scope_mismatch",
            approval_scope=None,
        )


def authority(target: str) -> AuthorityContext:
    return AuthorityContext(
        execution_id="m0-policy-broker",
        current_user_grants=(
            UserGrant(
                operation="filesystem.exists",
                target=target,
                payload_digest=None,
                account=None,
                consequences_digest=None,
            ),
        ),
        project_policy_refs=(),
    )


class PolicyBrokerAcceptanceTest(unittest.TestCase):
    def test_allowed_observation_has_recorded_policy_decision_before_adapter(self) -> None:
        events: list[str] = []
        capability = RecordingObservationCapability(events=events)
        policy_gate = RecordingPolicyGate(events)
        broker = EffectBroker.with_capabilities(
            {"filesystem.exists": capability},
            policy_gate=policy_gate,
        )
        request = CapabilityRequest("filesystem.exists", "/allowed", {})

        broker.invoke("filesystem.exists", request, authority("/allowed"))

        self.assertEqual(["policy:allow", "adapter"], events)

    def test_denied_observation_never_reaches_adapter(self) -> None:
        events: list[str] = []
        capability = RecordingObservationCapability(events=events)
        policy_gate = RecordingPolicyGate(events)
        broker = EffectBroker.with_capabilities(
            {"filesystem.exists": capability},
            policy_gate=policy_gate,
        )
        request = CapabilityRequest("filesystem.exists", "/denied", {})

        broker.invoke("filesystem.exists", request, authority("/allowed"))

        self.assertEqual(["policy:deny"], events)

    def test_public_request_cannot_select_an_adapter_or_supply_invocation_id(self) -> None:
        fields = set(CapabilityRequest.__dataclass_fields__)

        self.assertTrue(fields.isdisjoint({"adapter", "capability", "invocation_id"}))


if __name__ == "__main__":
    unittest.main()
