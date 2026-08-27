from dataclasses import dataclass
from enum import Enum


JsonScalar = str | int | float | bool | None
JsonValue = JsonScalar | list["JsonValue"] | dict[str, "JsonValue"]


class VerificationMethod(Enum):
    DETERMINISTIC = "deterministic"
    DIRECT_OBSERVATION = "direct_observation"
    AUTHORITATIVE_SOURCE = "authoritative_source"
    SEMANTIC_REVIEW = "semantic_review"


class ConstraintKind(Enum):
    HARD = "hard"
    SOFT = "soft"
    OPTIMIZATION = "optimization"


@dataclass(frozen=True)
class Constraint:
    kind: ConstraintKind
    statement: str
    source: str


@dataclass(frozen=True)
class ExpectedOutcome:
    id: str
    description: str


@dataclass(frozen=True)
class ObservableCondition:
    source_kind: str
    fact_key: str
    operator: str
    expected_value: JsonValue


@dataclass(frozen=True)
class SuccessCriterion:
    id: str
    description: str
    critical: bool
    outcome_id: str
    observable_condition: ObservableCondition | None
    required_method: VerificationMethod
