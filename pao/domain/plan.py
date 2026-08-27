from dataclasses import dataclass
from typing import Mapping

from pao.domain.criteria import JsonValue
from pao.domain.status import ExecutionStatus, VerificationStatus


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
