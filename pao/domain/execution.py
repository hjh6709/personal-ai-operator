from dataclasses import dataclass
from enum import Enum

from pao.domain.criteria import Constraint, ExpectedOutcome, SuccessCriterion


@dataclass(frozen=True)
class ResourceLimits:
    max_attempts: int
    max_replans: int
    wall_seconds: float
    cost_units: float


@dataclass(frozen=True)
class ExecutionSpec:
    id: str
    goal: str
    expected_outcome: ExpectedOutcome
    success_criteria: tuple[SuccessCriterion, ...]
    constraints: tuple[Constraint, ...]
    resource_limits: ResourceLimits
    version: int


class IntentResolution(Enum):
    INFER = "infer"
    INSPECT = "inspect"
    RESEARCH = "research"
    USE_REVERSIBLE_DEFAULT = "use_reversible_default"
    ASK_USER = "ask_user"


@dataclass(frozen=True)
class AmbiguityAssessment:
    safely_inferable: bool
    locally_observable: bool
    externally_verifiable: bool
    reversible_low_impact: bool
    material: bool
    irreversible_or_high_impact: bool
