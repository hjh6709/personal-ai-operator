from dataclasses import dataclass
from typing import Mapping

from pao.domain.criteria import JsonValue
from pao.domain.effect import CapabilityRequest
from pao.domain.execution import ExecutionSpec
from pao.domain.status import ExecutionStatus, VerificationStatus


@dataclass(frozen=True)
class Step:
    id: str
    objective: str
    capability_id: str
    expected_evidence: tuple[str, ...]
    dependencies: tuple[str, ...]
    status: str
    attempts: int
    observation_refs: tuple[str, ...]


@dataclass(frozen=True)
class WorkerProposal:
    candidate_spec: ExecutionSpec | None
    proposed_steps: tuple[Step, ...]
    capability_requests: tuple[CapabilityRequest, ...]


@dataclass(frozen=True)
class ExecutionEvent:
    execution_id: str
    sequence: int
    event_type: str
    payload: Mapping[str, JsonValue]


@dataclass(frozen=True)
class ExecutionSnapshot:
    execution_id: str
    execution_status: ExecutionStatus
    verification_status: VerificationStatus
    spec_version: int
    plan_version: int
