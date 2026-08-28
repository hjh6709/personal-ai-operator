from pathlib import Path
from typing import Protocol

from pao.domain.authority import AuthorityContext, UserGrant
from pao.domain.effect import (
    EffectCategory,
    EffectRequest,
    PolicyDecision,
    PolicyOutcome,
)


class PolicyGate(Protocol):
    def decide(
        self,
        effect: EffectRequest,
        current_authority: AuthorityContext,
    ) -> PolicyDecision: ...


class RulePolicyGate:
    def decide(
        self,
        effect: EffectRequest,
        current_authority: AuthorityContext,
    ) -> PolicyDecision:
        if effect.description.category is not EffectCategory.OBSERVE:
            return _decision(effect, PolicyOutcome.DENY, "unsupported_effect")

        allowed = any(
            _grant_matches(grant, effect) for grant in current_authority.current_user_grants
        )
        return _decision(
            effect,
            PolicyOutcome.ALLOW if allowed else PolicyOutcome.DENY,
            "scope_match" if allowed else "scope_mismatch",
        )


def _grant_matches(grant: UserGrant, effect: EffectRequest) -> bool:
    description = effect.description
    if grant.operation != description.operation:
        return False
    if description.operation == "filesystem.exists":
        return str(Path(grant.target).resolve()) == description.target
    return grant.target == description.target


def _decision(
    effect: EffectRequest,
    outcome: PolicyOutcome,
    reason_code: str,
) -> PolicyDecision:
    return PolicyDecision(
        invocation_id=effect.invocation_id,
        outcome=outcome,
        reason_code=reason_code,
        approval_scope=None,
    )
