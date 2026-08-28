import hashlib
from dataclasses import replace
from pathlib import Path

from pao.adapters.filesystem.mutate import ControlledFileWriter, MutationDenied
from pao.adapters.persistence.sqlite_events import SqliteEventStore
from pao.core.condition_evaluator import evidence_from_observation
from pao.core.effect_broker import EffectBroker
from pao.core.policy import RulePolicyGate
from pao.core.result_presenter import present_result
from pao.core.spec_sanity import check_spec
from pao.core.verification import verify
from pao.domain.authority import AuthorityContext
from pao.domain.criteria import (
    ExpectedOutcome,
    ObservableCondition,
    SuccessCriterion,
    VerificationMethod,
)
from pao.domain.effect import (
    CapabilityRequest,
    EffectRequest,
    PolicyDecision,
    PolicyOutcome,
)
from pao.domain.execution import ExecutionSpec, ResourceLimits
from pao.domain.plan import ExecutionEvent, ExecutionSnapshot
from pao.domain.result import ExecutionResult
from pao.domain.status import ExecutionStatus, VerificationStatus
from pao.ports.clock import SystemClock


DEFAULT_EVENT_DATABASE = Path(".artifacts/execution-events.sqlite3")


class _AuditTrail:
    def __init__(self, store: SqliteEventStore, execution_id: str) -> None:
        self._store = store
        self._execution_id = execution_id
        existing = store.load(execution_id)
        self._next_sequence = 1 + max(
            (event.sequence for event in existing),
            default=0,
        )

    @property
    def execution_id(self) -> str:
        return self._execution_id

    def append(self, event_type: str, payload: dict) -> None:
        self._store.append(
            ExecutionEvent(
                execution_id=self._execution_id,
                sequence=self._next_sequence,
                event_type=event_type,
                payload=payload,
            )
        )
        self._next_sequence += 1


class _AuditedPolicyGate:
    def __init__(self, trail: _AuditTrail) -> None:
        self._rules = RulePolicyGate()
        self._trail = trail
        self.last_decision: PolicyDecision | None = None

    def decide(
        self,
        effect: EffectRequest,
        current_authority: AuthorityContext,
    ) -> PolicyDecision:
        decision = self._rules.decide(effect, current_authority)
        self._trail.append(
            "policy.decided",
            {
                "invocation_id": effect.invocation_id,
                "operation": effect.description.operation,
                "target": effect.description.target,
                "payload_digest": effect.description.payload_digest,
                "account": effect.description.account,
                "consequences_digest": effect.description.consequences_digest,
                "outcome": decision.outcome.value,
                "reason_code": decision.reason_code,
            },
        )
        self.last_decision = decision
        return decision


def run_controlled_write(
    request: CapabilityRequest,
    authority: AuthorityContext,
) -> ExecutionResult:
    content = _required_text(request, "content")
    intended_digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
    canonical_target = Path(request.target).resolve()
    criterion = SuccessCriterion(
        id="file-content-matches",
        description="The target contains the requested content",
        critical=True,
        outcome_id="file-content-written",
        observable_condition=ObservableCondition(
            source_kind="LOCAL_FILESYSTEM",
            fact_key="content_sha256",
            operator="equals",
            expected_value=intended_digest,
        ),
        required_method=VerificationMethod.DIRECT_OBSERVATION,
    )
    spec = ExecutionSpec(
        id="m1-controlled-write-spec",
        goal="Write and verify the requested local file content",
        expected_outcome=ExpectedOutcome(
            "file-content-written",
            "The target contains the requested content",
        ),
        success_criteria=(criterion,),
        constraints=(),
        resource_limits=ResourceLimits(1, 0, 5.0, 1.0),
        version=1,
    )
    if check_spec(spec):
        raise ValueError("the controlled-write specification is structurally invalid")

    store = SqliteEventStore(DEFAULT_EVENT_DATABASE)
    trail = _AuditTrail(store, authority.execution_id)
    trail.append(
        "request.prepared",
        {
            "operation": request.operation,
            "target": str(canonical_target),
            "payload_digest": intended_digest,
            "consequences_digest": request.payload.get("consequences_digest"),
        },
    )
    store.save_snapshot(
        ExecutionSnapshot(
            execution_id=authority.execution_id,
            execution_status=ExecutionStatus.RUNNING,
            verification_status=VerificationStatus.NOT_CHECKED,
            spec_version=spec.version,
            plan_version=1,
        )
    )

    trusted_targets = tuple(
        Path(grant.target)
        for grant in authority.current_user_grants
        if grant.operation == request.operation
    )
    trusted_roots = tuple(
        Path(root)
        for root in (
            authority.project_policy.filesystem_roots
            if authority.project_policy is not None
            else ()
        )
    )
    writer = ControlledFileWriter(
        trusted_targets=trusted_targets,
        trusted_roots=trusted_roots,
        clock=SystemClock(),
    )
    policy_gate = _AuditedPolicyGate(trail)
    broker = EffectBroker.with_capabilities(
        {"filesystem.write": writer},
        policy_gate=policy_gate,
    )

    try:
        receipt = broker.invoke("filesystem.write", request, authority)
    except MutationDenied as error:
        trail.append(
            "effect.received",
            {"committed": False, "reason": str(error)},
        )
        return _finish_without_evidence(
            store,
            trail,
            spec,
            ExecutionStatus.FAILED,
            f"Mutation denied before modification: {error}",
        )

    trail.append(
        "effect.received",
        {
            "invocation_id": receipt.invocation_id,
            "committed": receipt.committed,
        },
    )
    decision = policy_gate.last_decision
    if decision is None:
        store.close()
        raise RuntimeError("broker returned without a recorded policy decision")
    if decision.outcome is PolicyOutcome.REQUIRE_APPROVAL:
        return _finish_without_evidence(
            store,
            trail,
            spec,
            ExecutionStatus.WAITING,
            "Current authority is insufficient; explicit approval is required.",
        )
    if decision.outcome is PolicyOutcome.DENY:
        return _finish_without_evidence(
            store,
            trail,
            spec,
            ExecutionStatus.FAILED,
            f"Mutation denied by policy: {decision.reason_code}.",
        )
    if receipt.observation is None:
        return _finish_without_evidence(
            store,
            trail,
            spec,
            ExecutionStatus.FAILED,
            "Mutation receipt contained no readback observation.",
        )

    observation = receipt.observation
    trail.append(
        "readback.observed",
        {
            "observation_id": observation.id,
            "source_ref": observation.source.locator,
            "facts": dict(observation.facts),
            "artifact_refs": list(observation.artifact_refs),
        },
    )
    item = evidence_from_observation(
        criterion,
        observation,
        evidence_id=f"evidence-{observation.id}",
        producer="controlled-file-writer-readback",
        scope=spec.id,
    )
    report = verify(spec, (item,))
    result = ExecutionResult(
        execution_status=ExecutionStatus.COMPLETED,
        verification_status=report.status,
        result_card=present_result(ExecutionStatus.COMPLETED, report),
        evidence_refs=(item.id,),
    )
    _record_result(store, trail, spec, result)
    store.close()
    return result


def _finish_without_evidence(
    store: SqliteEventStore,
    trail: _AuditTrail,
    spec: ExecutionSpec,
    execution_status: ExecutionStatus,
    reason: str,
) -> ExecutionResult:
    report = verify(spec, ())
    card = replace(present_result(execution_status, report), reason=reason)
    result = ExecutionResult(
        execution_status=execution_status,
        verification_status=report.status,
        result_card=card,
        evidence_refs=(),
    )
    _record_result(store, trail, spec, result)
    store.close()
    return result


def _record_result(
    store: SqliteEventStore,
    trail: _AuditTrail,
    spec: ExecutionSpec,
    result: ExecutionResult,
) -> None:
    trail.append(
        "verification.result",
        {
            "execution_status": result.execution_status.value,
            "verification_status": result.verification_status.value,
            "evidence_refs": list(result.evidence_refs),
        },
    )
    store.save_snapshot(
        ExecutionSnapshot(
            execution_id=trail.execution_id,
            execution_status=result.execution_status,
            verification_status=result.verification_status,
            spec_version=spec.version,
            plan_version=1,
        )
    )


def _required_text(request: CapabilityRequest, key: str) -> str:
    value = request.payload.get(key)
    if not isinstance(value, str):
        raise ValueError(f"{key} must be text")
    return value
