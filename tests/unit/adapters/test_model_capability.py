import hashlib
import unittest
from dataclasses import dataclass

from pao.adapters.model.capability import ModelGenerateCapability
from pao.adapters.model.fixture import DeterministicFixtureProvider
from pao.core.effect_broker import EffectBroker
from pao.core.policy import PolicyGate, RulePolicyGate
from pao.domain.authority import AuthorityContext, ProjectPolicy, UserGrant
from pao.domain.effect import (
    CapabilityRequest,
    EffectRequest,
    PaidCostClass,
    PolicyDecision,
)
from pao.ports.model_provider import ModelProviderTimeout, ModelProviderUnavailable


@dataclass
class RecordingPolicyGate(PolicyGate):
    rules: RulePolicyGate
    order: list[str]

    def decide(
        self,
        effect: EffectRequest,
        current_authority: AuthorityContext,
    ) -> PolicyDecision:
        self.order.append("policy")
        return self.rules.decide(effect, current_authority)


def request(**changes: str) -> CapabilityRequest:
    payload = {
        "task_context": "Fix whitespace handling",
        "repository_context": "FILE login.py SHA256 abc\ncurrent source",
    }
    payload.update(changes)
    return CapabilityRequest("model.generate", "provider://fixture", payload)


def authority(
    capability: ModelGenerateCapability,
    capability_request: CapabilityRequest,
    *,
    require_zero_paid_cost: bool = True,
) -> AuthorityContext:
    effect = capability.describe_effect(capability_request)
    return AuthorityContext(
        execution_id="model-execution",
        current_user_grants=(
            UserGrant(
                effect.operation,
                effect.target,
                None,
                effect.account,
                None,
            ),
        ),
        project_policy_refs=("required-zero-paid",),
        project_policy=ProjectPolicy(
            require_zero_paid_cost=require_zero_paid_cost,
        ),
    )


class ModelGenerateCapabilityTest(unittest.TestCase):
    def test_policy_precedes_fixture_provider_execution(self) -> None:
        order: list[str] = []
        provider = DeterministicFixtureProvider(
            provider_id="fixture",
            provider_version="1",
            output_text='{"candidate_spec":null}',
            on_generate=lambda: order.append("provider"),
        )
        capability = ModelGenerateCapability(
            provider,
            account="fixture-account",
            paid_cost_class=PaidCostClass.ZERO_PAID,
        )
        item = request()
        receipt = EffectBroker.with_capabilities(
            {"model.generate": capability},
            policy_gate=RecordingPolicyGate(RulePolicyGate(), order),
        ).invoke("model.generate", item, authority(capability, item))

        self.assertEqual(["policy", "provider"], order)
        self.assertEqual("completed", receipt.observation.facts["status"])
        self.assertEqual("fixture", receipt.observation.facts["provider_id"])

    def test_paid_or_unknown_provider_is_denied_before_execution(self) -> None:
        for paid_cost_class in (
            PaidCostClass.MAY_INCUR_PAID_COST,
            PaidCostClass.UNKNOWN,
        ):
            with self.subTest(paid_cost_class=paid_cost_class):
                calls: list[str] = []
                provider = DeterministicFixtureProvider(
                    provider_id="fixture",
                    provider_version="1",
                    output_text="{}",
                    on_generate=lambda: calls.append("provider"),
                )
                capability = ModelGenerateCapability(
                    provider,
                    account="fixture-account",
                    paid_cost_class=paid_cost_class,
                )
                item = request()

                receipt = EffectBroker.with_capabilities(
                    {"model.generate": capability}
                ).invoke("model.generate", item, authority(capability, item))

                self.assertIsNone(receipt.observation)
                self.assertEqual([], calls)

    def test_description_binds_prompt_digest_and_rejects_cost_claims(self) -> None:
        capability = ModelGenerateCapability(
            DeterministicFixtureProvider("fixture", "1", "{}"),
            account="fixture-account",
            paid_cost_class=PaidCostClass.ZERO_PAID,
        )
        item = request()

        description = capability.describe_effect(item)

        expected = hashlib.sha256(
            (
                "Fix whitespace handling\0"
                "FILE login.py SHA256 abc\ncurrent source"
            ).encode("utf-8")
        ).hexdigest()
        self.assertEqual(expected, description.payload_digest)
        self.assertEqual(PaidCostClass.ZERO_PAID, description.paid_cost_class)
        with self.assertRaises(ValueError):
            capability.describe_effect(
                request(
                    paid_cost_class="may_incur_paid_cost",
                    enable_billing="true",
                )
            )

    def test_timeout_and_unavailable_become_bounded_provider_observations(self) -> None:
        for failure, status in (
            (ModelProviderTimeout("timeout"), "timeout"),
            (ModelProviderUnavailable("offline"), "unavailable"),
        ):
            with self.subTest(status=status):
                provider = DeterministicFixtureProvider(
                    "fixture",
                    "1",
                    failure=failure,
                )
                capability = ModelGenerateCapability(
                    provider,
                    account="fixture-account",
                    paid_cost_class=PaidCostClass.ZERO_PAID,
                )
                item = request()

                receipt = EffectBroker.with_capabilities(
                    {"model.generate": capability}
                ).invoke("model.generate", item, authority(capability, item))

                self.assertEqual(status, receipt.observation.facts["status"])
                self.assertNotIn("output_text", receipt.observation.facts)


if __name__ == "__main__":
    unittest.main()
