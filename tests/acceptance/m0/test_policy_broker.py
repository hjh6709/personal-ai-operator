import unittest
from dataclasses import dataclass

from pao.core.effect_broker import EffectBroker
from pao.domain.authority import AuthorityContext, UserGrant
from pao.domain.effect import (
    CapabilityReceipt,
    CapabilityRequest,
    EffectCategory,
    EffectDescription,
    Externality,
    ResourceCost,
    Reversibility,
)


@dataclass
class RecordingObservationCapability:
    calls: int = 0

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
        self.calls += 1
        return CapabilityReceipt(
            invocation_id="assigned-by-broker",
            committed=False,
            observation=None,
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
        capability = RecordingObservationCapability()
        broker = EffectBroker.with_capabilities({"filesystem.exists": capability})
        request = CapabilityRequest("filesystem.exists", "/allowed", {})

        receipt = broker.invoke("filesystem.exists", request, authority("/allowed"))

        self.assertEqual(1, capability.calls)
        self.assertTrue(broker.policy_decision_for(receipt.invocation_id).is_allow)

    def test_denied_observation_never_reaches_adapter(self) -> None:
        capability = RecordingObservationCapability()
        broker = EffectBroker.with_capabilities({"filesystem.exists": capability})
        request = CapabilityRequest("filesystem.exists", "/denied", {})

        receipt = broker.invoke("filesystem.exists", request, authority("/allowed"))

        self.assertEqual(0, capability.calls)
        self.assertTrue(broker.policy_decision_for(receipt.invocation_id).is_deny)

    def test_public_request_cannot_select_an_adapter_or_supply_invocation_id(self) -> None:
        fields = set(CapabilityRequest.__dataclass_fields__)

        self.assertTrue(fields.isdisjoint({"adapter", "capability", "invocation_id"}))


if __name__ == "__main__":
    unittest.main()
