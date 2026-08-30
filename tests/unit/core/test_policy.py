import unittest
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, cast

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
    PolicyOutcome,
    PaidCostClass,
    ResourceCost,
    Reversibility,
)


def description(
    *,
    operation: str = "filesystem.write",
    target: str = "/trusted/result.txt",
    category: EffectCategory = EffectCategory.MUTATE,
    reversibility: Reversibility = Reversibility.REVERSIBLE,
    sensitive_data: bool = False,
    resource_units: float = 1.0,
    payload_digest: str = "payload-v1",
    account: str | None = None,
    consequences_digest: str = "replace-local-file",
    paid_cost_class: PaidCostClass | None = PaidCostClass.ZERO_PAID,
) -> EffectDescription:
    return EffectDescription(
        operation=operation,
        target=target,
        category=category,
        reversibility=reversibility,
        externality=(
            Externality.WORKING_STATE
            if category in {EffectCategory.OBSERVE, EffectCategory.MUTATE}
            else Externality.EXTERNAL_SYSTEM
        ),
        sensitive_data=sensitive_data,
        resource_cost=ResourceCost(resource_units),
        payload_digest=payload_digest,
        target_identity_digest=None,
        account=account,
        consequences_digest=consequences_digest,
        paid_cost_class=paid_cost_class,
    )


def effect(item: EffectDescription | None = None) -> EffectRequest:
    return EffectRequest(
        invocation_id="invocation-1",
        execution_id="execution-1",
        description=item or description(),
    )


def grant_for(item: EffectDescription) -> UserGrant:
    return UserGrant(
        operation=item.operation,
        target=item.target,
        payload_digest=item.payload_digest,
        account=item.account,
        consequences_digest=item.consequences_digest,
    )


def authority(
    *grants: UserGrant,
    project_policy: ProjectPolicy | None = None,
) -> AuthorityContext:
    return AuthorityContext(
        execution_id="execution-1",
        current_user_grants=tuple(grants),
        project_policy_refs=(),
        project_policy=project_policy,
    )


class RulePolicyGateTest(unittest.TestCase):
    def setUp(self) -> None:
        self.gate = RulePolicyGate()

    def test_scoped_observation_with_current_authority_is_allowed(self) -> None:
        item = description(
            operation="filesystem.exists",
            category=EffectCategory.OBSERVE,
            payload_digest="empty-payload",
            consequences_digest="",
        )
        observation_grant = replace(grant_for(item), payload_digest=None)

        decision = self.gate.decide(effect(item), authority(observation_grant))

        self.assertEqual(PolicyOutcome.ALLOW, decision.outcome)

    def test_observation_without_scope_is_denied(self) -> None:
        item = description(
            operation="filesystem.exists",
            category=EffectCategory.OBSERVE,
            payload_digest="empty-payload",
            consequences_digest="",
        )

        decision = self.gate.decide(effect(item), authority())

        self.assertEqual(PolicyOutcome.DENY, decision.outcome)
        self.assertEqual("scope_mismatch", decision.reason_code)

    def test_irreversible_observation_is_denied_even_with_authority(self) -> None:
        item = description(
            operation="filesystem.exists",
            category=EffectCategory.OBSERVE,
            reversibility=Reversibility.IRREVERSIBLE,
            payload_digest="empty-payload",
            consequences_digest="",
        )
        observation_grant = replace(grant_for(item), payload_digest=None)

        decision = self.gate.decide(effect(item), authority(observation_grant))

        self.assertEqual(PolicyOutcome.DENY, decision.outcome)
        self.assertEqual("invalid_observation_reversibility", decision.reason_code)

    def test_exact_reversible_mutation_authority_is_allowed(self) -> None:
        item = description()

        decision = self.gate.decide(effect(item), authority(grant_for(item)))

        self.assertEqual(PolicyOutcome.ALLOW, decision.outcome)

    def test_exact_compensatable_mutation_authority_is_allowed(self) -> None:
        item = description(reversibility=Reversibility.COMPENSATABLE)

        decision = self.gate.decide(effect(item), authority(grant_for(item)))

        self.assertEqual(PolicyOutcome.ALLOW, decision.outcome)

    def test_missing_mutation_authority_requires_exact_approval_scope(self) -> None:
        item = description(account="local-user")

        decision = self.gate.decide(effect(item), authority())

        self.assertEqual(PolicyOutcome.REQUIRE_APPROVAL, decision.outcome)
        self.assertEqual(
            (
                item.operation,
                item.target,
                item.payload_digest,
                item.account,
                item.consequences_digest,
            ),
            (
                decision.approval_scope.operation,
                decision.approval_scope.target,
                decision.approval_scope.payload_digest,
                decision.approval_scope.account,
                decision.approval_scope.consequences_digest,
            ),
        )

    def test_material_approval_mismatch_requires_fresh_approval(self) -> None:
        approved = description(account="approved-account")
        exact_grant = grant_for(approved)
        changed_effects = (
            replace(approved, target="/trusted/other.txt"),
            replace(approved, payload_digest="payload-v2"),
            replace(approved, account="other-account"),
            replace(approved, consequences_digest="different-consequence"),
        )

        for changed in changed_effects:
            with self.subTest(changed=changed):
                decision = self.gate.decide(
                    effect(changed),
                    authority(exact_grant),
                )
                self.assertEqual(PolicyOutcome.REQUIRE_APPROVAL, decision.outcome)
                self.assertEqual(changed.target, decision.approval_scope.target)
                self.assertEqual(
                    changed.payload_digest,
                    decision.approval_scope.payload_digest,
                )

    def test_externalization_requires_exact_current_authority(self) -> None:
        item = description(
            operation="message.send",
            target="account://recipient",
            category=EffectCategory.EXTERNALIZE,
            reversibility=Reversibility.IRREVERSIBLE,
            account="sender-account",
            consequences_digest="send-message",
        )

        missing = self.gate.decide(effect(item), authority())
        allowed = self.gate.decide(effect(item), authority(grant_for(item)))

        self.assertEqual(PolicyOutcome.REQUIRE_APPROVAL, missing.outcome)
        self.assertEqual(PolicyOutcome.ALLOW, allowed.outcome)

    def test_destructive_effect_requires_exact_current_authority(self) -> None:
        item = description(
            operation="filesystem.delete",
            category=EffectCategory.DESTRUCTIVE,
            reversibility=Reversibility.IRREVERSIBLE,
            consequences_digest="permanent-delete",
        )

        missing = self.gate.decide(effect(item), authority())
        allowed = self.gate.decide(effect(item), authority(grant_for(item)))

        self.assertEqual(PolicyOutcome.REQUIRE_APPROVAL, missing.outcome)
        self.assertEqual(PolicyOutcome.ALLOW, allowed.outcome)

    def test_explicit_project_denial_overrides_exact_current_authority(self) -> None:
        item = description()
        policy = ProjectPolicy(denied_operations=(item.operation,))

        decision = self.gate.decide(
            effect(item),
            authority(grant_for(item), project_policy=policy),
        )

        self.assertEqual(PolicyOutcome.DENY, decision.outcome)
        self.assertEqual("operation_denied", decision.reason_code)

    def test_trusted_filesystem_root_cannot_be_widened_by_exact_request_target(self) -> None:
        item = description(target="/outside/result.txt")
        policy = ProjectPolicy(filesystem_roots=("/trusted",))

        decision = self.gate.decide(
            effect(item),
            authority(grant_for(item), project_policy=policy),
        )

        self.assertEqual(PolicyOutcome.DENY, decision.outcome)
        self.assertEqual("filesystem_scope_denied", decision.reason_code)

    def test_in_root_target_still_requires_current_mutation_authority(self) -> None:
        item = description(target="/trusted/result.txt")
        policy = ProjectPolicy(filesystem_roots=("/trusted",))

        decision = self.gate.decide(
            effect(item),
            authority(project_policy=policy),
        )

        self.assertEqual(PolicyOutcome.REQUIRE_APPROVAL, decision.outcome)

    def test_sensitive_data_can_be_explicitly_denied_by_project_policy(self) -> None:
        item = description(sensitive_data=True)
        policy = ProjectPolicy(deny_sensitive_data=True)

        decision = self.gate.decide(
            effect(item),
            authority(grant_for(item), project_policy=policy),
        )

        self.assertEqual(PolicyOutcome.DENY, decision.outcome)
        self.assertEqual("sensitive_data_denied", decision.reason_code)

    def test_resource_bound_overrides_exact_current_authority(self) -> None:
        item = description(resource_units=2.0)
        policy = ProjectPolicy(max_resource_units=1.0)

        decision = self.gate.decide(
            effect(item),
            authority(grant_for(item), project_policy=policy),
        )

        self.assertEqual(PolicyOutcome.DENY, decision.outcome)
        self.assertEqual("resource_limit_exceeded", decision.reason_code)

    def test_working_state_operations_default_empty_preserves_m1_approval(self) -> None:
        item = description(target="/disposable/result.py")
        policy = ProjectPolicy(filesystem_roots=("/disposable",))

        decision = RulePolicyGate(
            trusted_working_state_roots=(Path("/disposable"),)
        ).decide(effect(item), authority(project_policy=policy))

        self.assertEqual((), policy.allowed_working_state_operations)
        self.assertEqual(PolicyOutcome.REQUIRE_APPROVAL, decision.outcome)

    def test_project_policy_root_alone_cannot_establish_working_state(self) -> None:
        item = description(target="/caller-selected/result.py")
        policy = ProjectPolicy(
            filesystem_roots=("/caller-selected",),
            allowed_working_state_operations=("filesystem.write",),
        )

        decision = RulePolicyGate().decide(
            effect(item),
            authority(project_policy=policy),
        )

        self.assertEqual(PolicyOutcome.REQUIRE_APPROVAL, decision.outcome)

    def test_unknown_operation_cannot_be_invented_by_project_policy(self) -> None:
        with self.assertRaisesRegex(ValueError, "worker.invented-effect"):
            ProjectPolicy(
                filesystem_roots=("/disposable",),
                allowed_working_state_operations=("worker.invented-effect",),
            )

    def test_working_state_policy_never_authorizes_high_impact_effects(self) -> None:
        policy = ProjectPolicy(
            filesystem_roots=("/disposable",),
            allowed_working_state_operations=(
                "filesystem.write",
            ),
        )
        gate = RulePolicyGate(trusted_working_state_roots=(Path("/disposable"),))
        disallowed = (
            replace(
                description(target="/disposable/result.py"),
                reversibility=Reversibility.IRREVERSIBLE,
            ),
            replace(
                description(target="/disposable/result.py"),
                externality=Externality.USER_SYSTEM,
            ),
            description(
                operation="git.push",
                target="origin",
                category=EffectCategory.EXTERNALIZE,
                reversibility=Reversibility.IRREVERSIBLE,
            ),
            description(
                operation="deploy.run",
                target="production",
                category=EffectCategory.DESTRUCTIVE,
                reversibility=Reversibility.IRREVERSIBLE,
            ),
        )

        for item in disallowed:
            with self.subTest(operation=item.operation, externality=item.externality):
                decision = gate.decide(effect(item), authority(project_policy=policy))
                self.assertIsNot(PolicyOutcome.ALLOW, decision.outcome)

    def test_exact_user_grant_still_authorizes_non_disposable_mutation(self) -> None:
        item = replace(
            description(target="/user-owned/result.txt"),
            externality=Externality.USER_SYSTEM,
        )
        policy = ProjectPolicy(
            allowed_working_state_operations=("filesystem.write",),
        )

        decision = RulePolicyGate().decide(
            effect(item),
            authority(grant_for(item), project_policy=policy),
        )

        self.assertEqual(PolicyOutcome.ALLOW, decision.outcome)
        self.assertEqual("exact_authority_match", decision.reason_code)

    def test_required_zero_paid_policy_allows_only_explicit_trusted_zero(self) -> None:
        policy = ProjectPolicy(require_zero_paid_cost=True)
        zero_paid = description(paid_cost_class=PaidCostClass.ZERO_PAID)

        decision = self.gate.decide(
            effect(zero_paid),
            authority(grant_for(zero_paid), project_policy=policy),
        )

        self.assertEqual(PolicyOutcome.ALLOW, decision.outcome)

    def test_required_zero_paid_policy_denies_paid_unknown_or_missing_cost(self) -> None:
        policy = ProjectPolicy(require_zero_paid_cost=True)
        cases = (
            (PaidCostClass.MAY_INCUR_PAID_COST, "paid_cost_denied"),
            (PaidCostClass.UNKNOWN, "paid_cost_unknown"),
            (None, "paid_cost_unknown"),
        )

        for paid_cost_class, reason in cases:
            with self.subTest(paid_cost_class=paid_cost_class):
                item = description(paid_cost_class=paid_cost_class)
                decision = self.gate.decide(
                    effect(item),
                    authority(grant_for(item), project_policy=policy),
                )
                self.assertEqual(PolicyOutcome.DENY, decision.outcome)
                self.assertEqual(reason, decision.reason_code)

    def test_malformed_cost_classification_is_unknown_not_zero_paid(self) -> None:
        item = description(
            paid_cost_class=cast(Any, "zero_paid"),
        )

        decision = self.gate.decide(
            effect(item),
            authority(
                grant_for(item),
                project_policy=ProjectPolicy(require_zero_paid_cost=True),
            ),
        )

        self.assertEqual(PolicyOutcome.DENY, decision.outcome)
        self.assertEqual("paid_cost_unknown", decision.reason_code)


@dataclass
class FixedWriteCapability:
    executions: list[str]
    effect_description: EffectDescription

    def describe_effect(self, request: CapabilityRequest) -> EffectDescription:
        return self.effect_description

    def _execute(self, request: CapabilityRequest) -> CapabilityReceipt:
        self.executions.append("executed")
        return CapabilityReceipt("assigned-by-broker", True, None)


class EffectBrokerRegistryTest(unittest.TestCase):
    def test_request_operation_cannot_select_a_different_registered_effect(self) -> None:
        executions: list[str] = []
        item = description()
        broker = EffectBroker.with_capabilities(
            {"filesystem.write": FixedWriteCapability(executions, item)}
        )

        with self.assertRaises(ValueError):
            broker.invoke(
                "filesystem.write",
                CapabilityRequest(
                    "filesystem.delete",
                    item.target,
                    {"allowed_root": str(Path(item.target).parent)},
                ),
                authority(grant_for(item)),
            )

        self.assertEqual([], executions)

    def test_request_allowed_root_cannot_widen_trusted_project_scope(self) -> None:
        executions: list[str] = []
        item = description(target="/outside/result.txt")
        broker = EffectBroker.with_capabilities(
            {"filesystem.write": FixedWriteCapability(executions, item)}
        )
        current_authority = authority(
            grant_for(item),
            project_policy=ProjectPolicy(filesystem_roots=("/trusted",)),
        )

        receipt = broker.invoke(
            "filesystem.write",
            CapabilityRequest(
                "filesystem.write",
                item.target,
                {"allowed_root": "/"},
            ),
            current_authority,
        )

        self.assertFalse(receipt.committed)
        self.assertEqual([], executions)


if __name__ == "__main__":
    unittest.main()
