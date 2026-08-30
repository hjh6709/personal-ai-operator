from dataclasses import dataclass
from enum import Enum
from typing import Mapping

from pao.domain.criteria import JsonValue
from pao.domain.observation import Observation


class EffectCategory(Enum):
    OBSERVE = "observe"
    MUTATE = "mutate"
    EXTERNALIZE = "externalize"
    DESTRUCTIVE = "destructive"


class Reversibility(Enum):
    REVERSIBLE = "reversible"
    COMPENSATABLE = "compensatable"
    IRREVERSIBLE = "irreversible"


class Externality(Enum):
    WORKING_STATE = "working_state"
    USER_SYSTEM = "user_system"
    EXTERNAL_SYSTEM = "external_system"


class PaidCostClass(Enum):
    ZERO_PAID = "zero_paid"
    MAY_INCUR_PAID_COST = "may_incur_paid_cost"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class ResourceCost:
    units: float


@dataclass(frozen=True)
class ApprovalScope:
    operation: str
    target: str
    payload_digest: str
    account: str | None
    consequences_digest: str


class PolicyOutcome(Enum):
    ALLOW = "allow"
    DENY = "deny"
    REQUIRE_APPROVAL = "require_approval"


@dataclass(frozen=True)
class EffectDescription:
    operation: str
    target: str
    category: EffectCategory
    reversibility: Reversibility
    externality: Externality
    sensitive_data: bool
    resource_cost: ResourceCost
    payload_digest: str
    target_identity_digest: str | None
    account: str | None = None
    consequences_digest: str = ""
    paid_cost_class: PaidCostClass | None = None


@dataclass(frozen=True)
class EffectRequest:
    invocation_id: str
    execution_id: str
    description: EffectDescription


@dataclass(frozen=True)
class PolicyDecision:
    invocation_id: str
    outcome: PolicyOutcome
    reason_code: str
    approval_scope: ApprovalScope | None


@dataclass(frozen=True)
class CapabilityRequest:
    operation: str
    target: str
    payload: Mapping[str, JsonValue]


@dataclass(frozen=True)
class CapabilityReceipt:
    invocation_id: str
    committed: bool | None
    observation: Observation | None
