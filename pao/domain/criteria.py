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


class ConstraintParticipation(Enum):
    DESCRIPTIVE = "descriptive"
    CRITICAL_RUNTIME = "critical_runtime"


class ConstraintProofMechanism(Enum):
    DETERMINISTIC_ENFORCEMENT = "deterministic_enforcement"
    OBSERVATION = "observation"


@dataclass(frozen=True)
class Constraint:
    kind: ConstraintKind
    statement: str
    source: str
    participation: ConstraintParticipation = ConstraintParticipation.DESCRIPTIVE
    proof_mechanism: ConstraintProofMechanism | None = None
    observable_condition: "ObservableCondition | None" = None
    required_method: VerificationMethod = VerificationMethod.DETERMINISTIC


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
