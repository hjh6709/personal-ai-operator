import unittest
from dataclasses import FrozenInstanceError

from pao.core.state_machine import transition
from pao.domain.plan import ExecutionEvent, ExecutionSnapshot
from pao.domain.status import ExecutionStatus, VerificationStatus


def snapshot(status: ExecutionStatus = ExecutionStatus.PENDING) -> ExecutionSnapshot:
    return ExecutionSnapshot(
        execution_id="execution-1",
        execution_status=status,
        verification_status=VerificationStatus.NOT_CHECKED,
        spec_version=1,
        plan_version=1,
    )


def event(event_type: str, **payload: object) -> ExecutionEvent:
    return ExecutionEvent(
        execution_id="execution-1",
        sequence=1,
        event_type=event_type,
        payload=payload,
    )


class ExecutionStateMachineTest(unittest.TestCase):
    def test_pending_execution_can_start(self) -> None:
        updated = transition(snapshot(), event("execution.started"))

        self.assertEqual(ExecutionStatus.RUNNING, updated.execution_status)

    def test_pending_execution_can_wait_for_required_user_input(self) -> None:
        updated = transition(snapshot(), event("execution.waiting"))

        self.assertEqual(ExecutionStatus.WAITING, updated.execution_status)

    def test_running_execution_can_wait_then_resume(self) -> None:
        waiting = transition(
            snapshot(ExecutionStatus.RUNNING),
            event("execution.waiting"),
        )
        resumed = transition(waiting, event("execution.resumed"))

        self.assertEqual(ExecutionStatus.RUNNING, resumed.execution_status)

    def test_running_execution_can_complete(self) -> None:
        updated = transition(
            snapshot(ExecutionStatus.RUNNING),
            event("execution.completed"),
        )

        self.assertEqual(ExecutionStatus.COMPLETED, updated.execution_status)

    def test_running_execution_can_fail(self) -> None:
        updated = transition(
            snapshot(ExecutionStatus.RUNNING),
            event("execution.failed"),
        )

        self.assertEqual(ExecutionStatus.FAILED, updated.execution_status)

    def test_nonterminal_execution_can_abort(self) -> None:
        for status in (
            ExecutionStatus.PENDING,
            ExecutionStatus.RUNNING,
            ExecutionStatus.WAITING,
        ):
            with self.subTest(status=status):
                updated = transition(snapshot(status), event("execution.aborted"))
                self.assertEqual(ExecutionStatus.ABORTED, updated.execution_status)

    def test_terminal_execution_rejects_further_transitions(self) -> None:
        for status in (
            ExecutionStatus.COMPLETED,
            ExecutionStatus.FAILED,
            ExecutionStatus.ABORTED,
        ):
            with self.subTest(status=status):
                with self.assertRaises(ValueError):
                    transition(snapshot(status), event("execution.started"))

    def test_event_must_belong_to_execution(self) -> None:
        foreign_event = ExecutionEvent(
            execution_id="other-execution",
            sequence=1,
            event_type="execution.started",
            payload={},
        )

        with self.assertRaises(ValueError):
            transition(snapshot(), foreign_event)

    def test_unknown_event_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            transition(snapshot(), event("execution.teleported"))

    def test_plan_revision_increments_only_plan_version(self) -> None:
        updated = transition(
            snapshot(ExecutionStatus.RUNNING),
            event("plan.revised", plan_version=2),
        )

        self.assertEqual((1, 2), (updated.spec_version, updated.plan_version))

    def test_plan_revision_cannot_mutate_spec_version(self) -> None:
        with self.assertRaises(ValueError):
            transition(
                snapshot(ExecutionStatus.RUNNING),
                event("plan.revised", plan_version=2, spec_version=2),
            )

    def test_plan_revision_must_increment_by_one(self) -> None:
        with self.assertRaises(ValueError):
            transition(
                snapshot(ExecutionStatus.RUNNING),
                event("plan.revised", plan_version=3),
            )

    def test_spec_revision_increments_only_spec_version(self) -> None:
        updated = transition(
            snapshot(ExecutionStatus.WAITING),
            event("spec.revised", spec_version=2),
        )

        self.assertEqual((2, 1), (updated.spec_version, updated.plan_version))

    def test_spec_revision_must_increment_by_one(self) -> None:
        with self.assertRaises(ValueError):
            transition(
                snapshot(ExecutionStatus.WAITING),
                event("spec.revised", spec_version=4),
            )

    def test_snapshot_is_immutable(self) -> None:
        current = snapshot()

        with self.assertRaises(FrozenInstanceError):
            current.plan_version = 2  # type: ignore[misc]


if __name__ == "__main__":
    unittest.main()
