from pathlib import Path
from typing import Protocol

from pao.domain.authority import (
    WORKING_STATE_OPERATIONS,
    AuthorityContext,
    ProjectPolicy,
    UserGrant,
)
from pao.domain.effect import (
    ApprovalScope,
    EffectCategory,
    EffectDescription,
    EffectRequest,
    Externality,
    PolicyDecision,
    PolicyOutcome,
    PaidCostClass,
    Reversibility,
)


class PolicyGate(Protocol):
    def decide(
        self,
        effect: EffectRequest,
        current_authority: AuthorityContext,
    ) -> PolicyDecision: ...


class RulePolicyGate:
    def __init__(
        self,
        *,
        trusted_working_state_roots: tuple[Path, ...] = (),
    ) -> None:
        self._trusted_working_state_roots = tuple(
            root.resolve() for root in trusted_working_state_roots
        )

    def decide(
        self,
        effect: EffectRequest,
        current_authority: AuthorityContext,
    ) -> PolicyDecision:
        description = effect.description
        project_policy = current_authority.project_policy

        hard_denial = _hard_denial_reason(description, project_policy)
        if hard_denial is not None:
            return _decision(effect, PolicyOutcome.DENY, hard_denial)

        matching_grant = any(
            _grant_matches(grant, effect)
            for grant in current_authority.current_user_grants
        )
        if matching_grant:
            return _decision(effect, PolicyOutcome.ALLOW, "exact_authority_match")

        if self._working_state_policy_matches(description, project_policy):
            return _decision(effect, PolicyOutcome.ALLOW, "working_state_policy")

        if description.category is EffectCategory.OBSERVE:
            return _decision(effect, PolicyOutcome.DENY, "scope_mismatch")

        reason = (
            "irreversible_approval_required"
            if description.reversibility is Reversibility.IRREVERSIBLE
            else "approval_required"
        )
        return _decision(
            effect,
            PolicyOutcome.REQUIRE_APPROVAL,
            reason,
            approval_scope=_approval_scope(effect),
        )

    def _working_state_policy_matches(
        self,
        description: EffectDescription,
        project_policy: ProjectPolicy | None,
    ) -> bool:
        if project_policy is None or not self._trusted_working_state_roots:
            return False
        if not project_policy.filesystem_roots:
            return False
        if description.operation not in WORKING_STATE_OPERATIONS:
            return False
        if description.operation not in project_policy.allowed_working_state_operations:
            return False
        if description.category not in {EffectCategory.OBSERVE, EffectCategory.MUTATE}:
            return False
        if description.reversibility is not Reversibility.REVERSIBLE:
            return False
        if description.externality is not Externality.WORKING_STATE:
            return False
        if description.sensitive_data:
            return False
        return _inside_any_root(
            description.target,
            tuple(str(root) for root in self._trusted_working_state_roots),
        ) and _inside_any_root(description.target, project_policy.filesystem_roots)


def _grant_matches(grant: UserGrant, effect: EffectRequest) -> bool:
    description = effect.description
    if grant.operation != description.operation:
        return False
    if _canonical_target(grant.target, description.operation) != _canonical_target(
        description.target,
        description.operation,
    ):
        return False
    if description.category is EffectCategory.OBSERVE:
        return True
    return (
        grant.payload_digest == description.payload_digest
        and grant.account == description.account
        and grant.consequences_digest == description.consequences_digest
    )


def _hard_denial_reason(
    description: EffectDescription,
    project_policy: ProjectPolicy | None,
) -> str | None:
    if project_policy is not None and project_policy.require_zero_paid_cost:
        if description.paid_cost_class is PaidCostClass.MAY_INCUR_PAID_COST:
            return "paid_cost_denied"
        if description.paid_cost_class is not PaidCostClass.ZERO_PAID:
            return "paid_cost_unknown"
    if (
        description.category is EffectCategory.OBSERVE
        and description.reversibility is not Reversibility.REVERSIBLE
    ):
        return "invalid_observation_reversibility"
    if project_policy is None:
        return None
    if description.operation in project_policy.denied_operations:
        return "operation_denied"
    if (
        project_policy.max_resource_units is not None
        and description.resource_cost.units > project_policy.max_resource_units
    ):
        return "resource_limit_exceeded"
    if description.sensitive_data and project_policy.deny_sensitive_data:
        return "sensitive_data_denied"
    if (
        description.operation.startswith("filesystem.")
        and project_policy.filesystem_roots
        and not _inside_any_root(description.target, project_policy.filesystem_roots)
    ):
        return "filesystem_scope_denied"
    return None


def _inside_any_root(target: str, roots: tuple[str, ...]) -> bool:
    canonical_target = Path(target).resolve()
    return any(
        canonical_target == canonical_root
        or canonical_target.is_relative_to(canonical_root)
        for canonical_root in (Path(root).resolve() for root in roots)
    )


def _canonical_target(target: str, operation: str) -> str:
    if operation.startswith("filesystem."):
        return str(Path(target).resolve())
    return target


def _approval_scope(effect: EffectRequest) -> ApprovalScope:
    description = effect.description
    return ApprovalScope(
        operation=description.operation,
        target=description.target,
        payload_digest=description.payload_digest,
        account=description.account,
        consequences_digest=description.consequences_digest,
    )


def _decision(
    effect: EffectRequest,
    outcome: PolicyOutcome,
    reason_code: str,
    approval_scope: ApprovalScope | None = None,
) -> PolicyDecision:
    return PolicyDecision(
        invocation_id=effect.invocation_id,
        outcome=outcome,
        reason_code=reason_code,
        approval_scope=approval_scope,
    )
