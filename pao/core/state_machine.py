from dataclasses import replace

from pao.domain.plan import ExecutionEvent, ExecutionSnapshot
from pao.domain.status import ExecutionStatus


_TERMINAL_STATUSES = {
    ExecutionStatus.COMPLETED,
    ExecutionStatus.FAILED,
    ExecutionStatus.ABORTED,
}

_STATUS_TRANSITIONS = {
    (ExecutionStatus.PENDING, "execution.started"): ExecutionStatus.RUNNING,
    (ExecutionStatus.PENDING, "execution.waiting"): ExecutionStatus.WAITING,
    (ExecutionStatus.PENDING, "execution.failed"): ExecutionStatus.FAILED,
    (ExecutionStatus.PENDING, "execution.aborted"): ExecutionStatus.ABORTED,
    (ExecutionStatus.RUNNING, "execution.waiting"): ExecutionStatus.WAITING,
    (ExecutionStatus.RUNNING, "execution.completed"): ExecutionStatus.COMPLETED,
    (ExecutionStatus.RUNNING, "execution.failed"): ExecutionStatus.FAILED,
    (ExecutionStatus.RUNNING, "execution.aborted"): ExecutionStatus.ABORTED,
    (ExecutionStatus.WAITING, "execution.resumed"): ExecutionStatus.RUNNING,
    (ExecutionStatus.WAITING, "execution.failed"): ExecutionStatus.FAILED,
    (ExecutionStatus.WAITING, "execution.aborted"): ExecutionStatus.ABORTED,
}


def transition(
    snapshot: ExecutionSnapshot,
    event: ExecutionEvent,
) -> ExecutionSnapshot:
    if event.execution_id != snapshot.execution_id:
        raise ValueError("event belongs to a different execution")
    if snapshot.execution_status in _TERMINAL_STATUSES:
        raise ValueError("terminal executions cannot transition")

    if event.event_type == "plan.revised":
        return _revise_plan(snapshot, event)
    if event.event_type == "spec.revised":
        return _revise_spec(snapshot, event)

    next_status = _STATUS_TRANSITIONS.get(
        (snapshot.execution_status, event.event_type)
    )
    if next_status is None:
        raise ValueError(
            f"illegal transition from {snapshot.execution_status.value} "
            f"via {event.event_type!r}"
        )
    if "spec_version" in event.payload or "plan_version" in event.payload:
        raise ValueError("status events cannot mutate versions")
    return replace(snapshot, execution_status=next_status)


def _revise_plan(
    snapshot: ExecutionSnapshot,
    event: ExecutionEvent,
) -> ExecutionSnapshot:
    if set(event.payload) != {"plan_version"}:
        raise ValueError("plan revision may change only plan_version")
    plan_version = event.payload["plan_version"]
    if type(plan_version) is not int or plan_version != snapshot.plan_version + 1:
        raise ValueError("plan_version must increment by one")
    return replace(snapshot, plan_version=plan_version)


def _revise_spec(
    snapshot: ExecutionSnapshot,
    event: ExecutionEvent,
) -> ExecutionSnapshot:
    if set(event.payload) != {"spec_version"}:
        raise ValueError("spec revision may change only spec_version")
    spec_version = event.payload["spec_version"]
    if type(spec_version) is not int or spec_version != snapshot.spec_version + 1:
        raise ValueError("spec_version must increment by one")
    return replace(snapshot, spec_version=spec_version)
