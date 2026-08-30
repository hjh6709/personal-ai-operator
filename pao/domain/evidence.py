from dataclasses import dataclass
from enum import Enum

from pao.domain.criteria import Constraint, ObservableCondition
from pao.domain.status import VerificationStatus


class EvidenceDisposition(Enum):
    SUPPORTS = "supports"
    CONTRADICTS = "contradicts"
    INCONCLUSIVE = "inconclusive"


class EvidenceKind(Enum):
    DETERMINISTIC_CHECK = "deterministic_check"
    DIRECT_OBSERVATION = "direct_observation"
    AUTHORITATIVE_SOURCE = "authoritative_source"
    SEMANTIC_REVIEW = "semantic_review"
    PROCESS_PROVENANCE = "process_provenance"


class TrustClass(Enum):
    USER_STATEMENT = "user_statement"
    CURRENT_SYSTEM_OBSERVATION = "current_system_observation"
    AUTHORITATIVE_EXTERNAL_SOURCE = "authoritative_external_source"
    UNTRUSTED_EXTERNAL_CONTENT = "untrusted_external_content"
    WORKER_ASSERTION = "worker_assertion"


@dataclass(frozen=True)
class Evidence:
    id: str
    criterion_id: str
    observation_id: str
    source_ref: str
    kind: EvidenceKind
    observable_condition: ObservableCondition | None
    disposition: EvidenceDisposition
    trust_class: TrustClass
    producer: str
    scope: str


@dataclass(frozen=True)
class ConstraintEvidence:
    id: str
    constraint: Constraint
    execution_id: str
    observation_id: str
    source_ref: str
    kind: EvidenceKind
    observable_condition: ObservableCondition | None
    disposition: EvidenceDisposition
    trust_class: TrustClass
    producer: str
    scope: str


@dataclass(frozen=True)
class CriterionVerification:
    criterion_id: str
    status: VerificationStatus
    evidence_ids: tuple[str, ...]


@dataclass(frozen=True)
class ConstraintVerification:
    constraint: Constraint
    status: VerificationStatus
    evidence_ids: tuple[str, ...]


@dataclass(frozen=True)
class VerificationReport:
    status: VerificationStatus
    criteria: tuple[CriterionVerification, ...]
    unresolved_uncertainty: tuple[str, ...]
    constraints: tuple[ConstraintVerification, ...] = ()
