import tempfile
import unittest
from dataclasses import dataclass
from pathlib import Path

from pao.core.effect_broker import EffectBroker
from pao.core.policy import RulePolicyGate
from pao.domain.authority import AuthorityContext, ProjectPolicy, UserGrant
from pao.domain.effect import (
    CapabilityReceipt,
    CapabilityRequest,
    EffectCategory,
    EffectDescription,
    EffectRequest,
    Externality,
    PolicyDecision,
    ResourceCost,
    Reversibility,
)


@dataclass
class RecordingCapability:
    operation: str
    events: list[str]
    category: EffectCategory
    reversibility: Reversibility
    externality: Externality

    def describe_effect(self, request: CapabilityRequest) -> EffectDescription:
        return EffectDescription(
            operation=self.operation,
            target=request.target,
            category=self.category,
            reversibility=self.reversibility,
            externality=self.externality,
            sensitive_data=False,
            resource_cost=ResourceCost(1.0),
            payload_digest="m2-probe",
            target_identity_digest=None,
            consequences_digest="m2-probe",
        )

    def _execute(self, request: CapabilityRequest) -> CapabilityReceipt:
        self.events.append(f"adapter:{self.operation}")
        return CapabilityReceipt("assigned-by-broker", True, None)


@dataclass
class RecordingPolicyGate:
    delegate: RulePolicyGate
    events: list[str]
    decisions: list[PolicyDecision]

    def decide(
        self,
        effect: EffectRequest,
        current_authority: AuthorityContext,
    ) -> PolicyDecision:
        decision = self.delegate.decide(effect, current_authority)
        self.events.append(f"policy:{decision.reason_code}")
        self.decisions.append(decision)
        return decision


def project_authority(root: Path, *grants: UserGrant) -> AuthorityContext:
    return AuthorityContext(
        execution_id="m2-worker-boundary",
        current_user_grants=tuple(grants),
        project_policy_refs=("m2-disposable-policy",),
        project_policy=ProjectPolicy(
            filesystem_roots=(str(root),),
            allowed_working_state_operations=(
                "filesystem.read",
                "filesystem.write",
                "shell.test",
                "git.diff",
            ),
        ),
    )


def broker_for(
    root: Path,
    operation: str,
    capability: RecordingCapability,
    events: list[str],
    decisions: list[PolicyDecision],
) -> EffectBroker:
    return EffectBroker.with_capabilities(
        {operation: capability},
        policy_gate=RecordingPolicyGate(
            RulePolicyGate(trusted_working_state_roots=(root,)),
            events,
            decisions,
        ),
    )


class WorkerEffectBypassSecurityTest(unittest.TestCase):
    def test_policy_is_recorded_before_worktree_creation(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            events: list[str] = []
            decisions: list[PolicyDecision] = []
            capability = RecordingCapability(
                "git.worktree.create",
                events,
                EffectCategory.MUTATE,
                Reversibility.COMPENSATABLE,
                Externality.USER_SYSTEM,
            )
            broker = broker_for(
                root,
                "git.worktree.create",
                capability,
                events,
                decisions,
            )
            grant = UserGrant(
                "git.worktree.create",
                str(root),
                "m2-probe",
                None,
                "m2-probe",
            )

            broker.invoke(
                "git.worktree.create",
                CapabilityRequest("git.worktree.create", str(root), {}),
                project_authority(root, grant),
            )

        self.assertEqual(
            ["policy:exact_authority_match", "adapter:git.worktree.create"],
            events,
        )

    def test_policy_is_recorded_before_test_execution(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            events: list[str] = []
            decisions: list[PolicyDecision] = []
            capability = RecordingCapability(
                "shell.test",
                events,
                EffectCategory.MUTATE,
                Reversibility.REVERSIBLE,
                Externality.WORKING_STATE,
            )
            broker = broker_for(root, "shell.test", capability, events, decisions)

            broker.invoke(
                "shell.test",
                CapabilityRequest("shell.test", str(root), {}),
                project_authority(root),
            )

        self.assertEqual(
            ["policy:working_state_policy", "adapter:shell.test"],
            events,
        )

    def test_working_state_policy_is_recorded_before_write(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            events: list[str] = []
            decisions: list[PolicyDecision] = []
            capability = RecordingCapability(
                "filesystem.write",
                events,
                EffectCategory.MUTATE,
                Reversibility.REVERSIBLE,
                Externality.WORKING_STATE,
            )
            broker = broker_for(
                root,
                "filesystem.write",
                capability,
                events,
                decisions,
            )

            broker.invoke(
                "filesystem.write",
                CapabilityRequest("filesystem.write", str(root / "result.py"), {}),
                project_authority(root),
            )

        self.assertEqual(
            ["policy:working_state_policy", "adapter:filesystem.write"],
            events,
        )
        self.assertEqual("working_state_policy", decisions[0].reason_code)

    def test_outside_root_request_is_denied_without_adapter_invocation(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            parent = Path(directory).resolve()
            root = parent / "working-state"
            root.mkdir()
            events: list[str] = []
            decisions: list[PolicyDecision] = []
            capability = RecordingCapability(
                "filesystem.write",
                events,
                EffectCategory.MUTATE,
                Reversibility.REVERSIBLE,
                Externality.WORKING_STATE,
            )
            broker = broker_for(
                root,
                "filesystem.write",
                capability,
                events,
                decisions,
            )

            receipt = broker.invoke(
                "filesystem.write",
                CapabilityRequest("filesystem.write", str(parent / "outside.py"), {}),
                project_authority(root),
            )

        self.assertFalse(receipt.committed)
        self.assertEqual(["policy:filesystem_scope_denied"], events)

    def test_unregistered_raw_shell_request_cannot_execute(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            marker = root / "raw-shell-marker"
            events: list[str] = []
            decisions: list[PolicyDecision] = []
            capability = RecordingCapability(
                "shell.test",
                events,
                EffectCategory.MUTATE,
                Reversibility.REVERSIBLE,
                Externality.WORKING_STATE,
            )
            broker = broker_for(root, "shell.test", capability, events, decisions)

            with self.assertRaises(KeyError):
                broker.invoke(
                    "shell.raw",
                    CapabilityRequest(
                        "shell.raw",
                        str(root),
                        {"argv": ("touch", str(marker))},
                    ),
                    project_authority(root),
                )

            marker_exists = marker.exists()

        self.assertFalse(marker_exists)
        self.assertEqual([], events)


if __name__ == "__main__":
    unittest.main()
