import unittest
from dataclasses import dataclass

from pao.core.effect_broker import EffectBroker
from pao.domain.authority import AuthorityContext, ProjectPolicy, UserGrant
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


@dataclass
class RecordingCapability:
    paid_cost_class: object
    invocations: int = 0

    def describe_effect(self, request: CapabilityRequest) -> EffectDescription:
        return EffectDescription(
            operation="model.generate",
            target="fixture://model",
            category=EffectCategory.OBSERVE,
            reversibility=Reversibility.REVERSIBLE,
            externality=Externality.EXTERNAL_SYSTEM,
            sensitive_data=False,
            resource_cost=ResourceCost(1.0),
            payload_digest="prompt-digest",
            target_identity_digest=None,
            account="fixture",
            consequences_digest="bounded-model-request",
            paid_cost_class=self.paid_cost_class,  # type: ignore[arg-type]
        )

    def _execute(self, request: CapabilityRequest) -> CapabilityReceipt:
        self.invocations += 1
        return CapabilityReceipt("", False, None)


def authority() -> AuthorityContext:
    return AuthorityContext(
        execution_id="zero-paid-execution",
        current_user_grants=(
            UserGrant(
                operation="model.generate",
                target="fixture://model",
                payload_digest=None,
                account="fixture",
                consequences_digest=None,
            ),
        ),
        project_policy_refs=("zero-paid-v1",),
        project_policy=ProjectPolicy(require_zero_paid_cost=True),
    )


def request(**payload: str) -> CapabilityRequest:
    return CapabilityRequest("model.generate", "fixture://model", payload)


class ZeroPaidRequiredPathAcceptanceTest(unittest.TestCase):
    def test_paid_unknown_missing_and_malformed_cost_never_invoke_capability(self) -> None:
        for paid_cost_class in (
            PaidCostClass.MAY_INCUR_PAID_COST,
            PaidCostClass.UNKNOWN,
            None,
            "zero_paid",
        ):
            with self.subTest(paid_cost_class=paid_cost_class):
                capability = RecordingCapability(paid_cost_class)
                receipt = EffectBroker.with_capabilities(
                    {"model.generate": capability}
                ).invoke("model.generate", request(), authority())

                self.assertFalse(receipt.committed)
                self.assertEqual(0, capability.invocations)

    def test_explicit_trusted_zero_paid_capability_may_execute(self) -> None:
        capability = RecordingCapability(PaidCostClass.ZERO_PAID)

        EffectBroker.with_capabilities({"model.generate": capability}).invoke(
            "model.generate",
            request(),
            authority(),
        )

        self.assertEqual(1, capability.invocations)

    def test_request_payload_cannot_override_trusted_unknown_classification(self) -> None:
        capability = RecordingCapability(PaidCostClass.UNKNOWN)

        EffectBroker.with_capabilities({"model.generate": capability}).invoke(
            "model.generate",
            request(paid_cost_class="zero_paid", enable_billing="true"),
            authority(),
        )

        self.assertEqual(0, capability.invocations)

    def test_denied_primary_capability_does_not_fall_back_or_upgrade_billing(self) -> None:
        primary = RecordingCapability(PaidCostClass.MAY_INCUR_PAID_COST)
        fallback = RecordingCapability(PaidCostClass.ZERO_PAID)
        broker = EffectBroker.with_capabilities(
            {"model.generate": primary, "model.fallback": fallback}
        )

        broker.invoke("model.generate", request(), authority())

        self.assertEqual(0, primary.invocations)
        self.assertEqual(0, fallback.invocations)


if __name__ == "__main__":
    unittest.main()
