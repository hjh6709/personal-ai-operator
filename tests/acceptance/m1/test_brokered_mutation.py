import tempfile
import unittest
from dataclasses import dataclass
from inspect import signature
from pathlib import Path

from pao.core.effect_broker import EffectBroker
from pao.domain.authority import AuthorityContext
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
class RecordingMutationCapability:
    events: list[str]

    def describe_effect(self, request: CapabilityRequest) -> EffectDescription:
        return EffectDescription(
            operation=request.operation,
            target=request.target,
            category=EffectCategory.MUTATE,
            reversibility=Reversibility.REVERSIBLE,
            externality=Externality.WORKING_STATE,
            sensitive_data=False,
            resource_cost=ResourceCost(1.0),
            payload_digest="prepared-payload",
            target_identity_digest=None,
        )

    def _execute(self, request: CapabilityRequest) -> CapabilityReceipt:
        self.events.append("effector")
        Path(request.target).write_text("mutated", encoding="utf-8")
        return CapabilityReceipt("assigned-by-broker", True, None)


@dataclass
class RecordingPolicyGate:
    events: list[str]
    outcome: PolicyOutcome

    def decide(
        self,
        effect: EffectRequest,
        current_authority: AuthorityContext,
    ) -> PolicyDecision:
        self.events.append(f"policy:{self.outcome.value}")
        return PolicyDecision(
            invocation_id=effect.invocation_id,
            outcome=self.outcome,
            reason_code="m1-contract",
            approval_scope=None,
        )


def empty_authority() -> AuthorityContext:
    return AuthorityContext("m1-broker", (), ())


class BrokeredMutationAcceptanceTest(unittest.TestCase):
    def test_allowed_mutation_reaches_effector_only_after_policy(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "target.txt"
            events: list[str] = []
            broker = EffectBroker.with_capabilities(
                {"filesystem.write": RecordingMutationCapability(events)},
                policy_gate=RecordingPolicyGate(events, PolicyOutcome.ALLOW),
            )

            broker.invoke(
                "filesystem.write",
                CapabilityRequest("filesystem.write", str(target), {}),
                empty_authority(),
            )

        self.assertEqual(["policy:allow", "effector"], events)

    def test_denied_mutation_never_reaches_registered_effector(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "target.txt"
            target.write_text("original", encoding="utf-8")
            events: list[str] = []
            broker = EffectBroker.with_capabilities(
                {"filesystem.write": RecordingMutationCapability(events)},
                policy_gate=RecordingPolicyGate(events, PolicyOutcome.DENY),
            )

            broker.invoke(
                "filesystem.write",
                CapabilityRequest("filesystem.write", str(target), {}),
                empty_authority(),
            )

            final_content = target.read_text(encoding="utf-8")

        self.assertEqual(["policy:deny"], events)
        self.assertEqual("original", final_content)

    def test_public_request_cannot_carry_effector_or_authority_control(self) -> None:
        fields = set(CapabilityRequest.__dataclass_fields__)

        self.assertTrue(
            fields.isdisjoint(
                {"adapter", "capability", "effector", "authority", "invocation_id"}
            )
        )

    def test_workflow_surface_accepts_only_request_and_authority(self) -> None:
        from pao.workflows.controlled_write import run_controlled_write

        self.assertEqual(
            ("request", "authority"),
            tuple(signature(run_controlled_write).parameters),
        )


if __name__ == "__main__":
    unittest.main()
