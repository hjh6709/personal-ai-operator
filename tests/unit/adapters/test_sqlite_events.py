import tempfile
import unittest
from pathlib import Path

from pao.adapters.persistence.sqlite_events import SqliteEventStore
from pao.domain.plan import ExecutionEvent, ExecutionSnapshot
from pao.domain.status import ExecutionStatus, VerificationStatus


def event(sequence: int, event_type: str = "request.prepared") -> ExecutionEvent:
    return ExecutionEvent(
        execution_id="execution-1",
        sequence=sequence,
        event_type=event_type,
        payload={"payload_digest": f"digest-{sequence}"},
    )


def snapshot(
    execution_status: ExecutionStatus,
    verification_status: VerificationStatus,
) -> ExecutionSnapshot:
    return ExecutionSnapshot(
        execution_id="execution-1",
        execution_status=execution_status,
        verification_status=verification_status,
        spec_version=1,
        plan_version=1,
    )


class SqliteEventStoreTest(unittest.TestCase):
    def test_events_reconstruct_in_sequence_after_reopen(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "events.sqlite3"
            store = SqliteEventStore(database)
            store.append(event(1, "request.prepared"))
            store.append(event(2, "policy.decided"))
            store.append(event(3, "effect.received"))
            store.close()

            reopened = SqliteEventStore(database)
            reconstructed = reopened.load("execution-1")
            reopened.close()

        self.assertEqual((1, 2, 3), tuple(item.sequence for item in reconstructed))
        self.assertEqual(
            ("request.prepared", "policy.decided", "effect.received"),
            tuple(item.event_type for item in reconstructed),
        )

    def test_duplicate_event_sequence_cannot_overwrite_history(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = SqliteEventStore(Path(directory) / "events.sqlite3")
            store.append(event(1))

            with self.assertRaises(ValueError):
                store.append(event(1, "replacement"))

            reconstructed = store.load("execution-1")
            store.close()

        self.assertEqual(
            ("request.prepared",),
            tuple(e.event_type for e in reconstructed),
        )

    def test_first_event_must_start_at_sequence_one(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = SqliteEventStore(Path(directory) / "events.sqlite3")

            with self.assertRaisesRegex(ValueError, "expected 1"):
                store.append(event(3))

            reconstructed = store.load("execution-1")
            store.close()

        self.assertEqual((), reconstructed)

    def test_event_sequence_cannot_skip_the_next_value(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = SqliteEventStore(Path(directory) / "events.sqlite3")
            store.append(event(1))

            with self.assertRaisesRegex(ValueError, "expected 2"):
                store.append(event(3))

            reconstructed = store.load("execution-1")
            store.close()

        self.assertEqual((1,), tuple(item.sequence for item in reconstructed))

    def test_event_sequence_cannot_move_backward(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = SqliteEventStore(Path(directory) / "events.sqlite3")
            store.append(event(1))
            store.append(event(2))

            with self.assertRaisesRegex(ValueError, "expected 3"):
                store.append(event(1))

            reconstructed = store.load("execution-1")
            store.close()

        self.assertEqual((1, 2), tuple(item.sequence for item in reconstructed))

    def test_current_snapshot_is_replaced_without_rewriting_events(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = SqliteEventStore(Path(directory) / "events.sqlite3")
            store.append(event(1))
            store.save_snapshot(
                snapshot(ExecutionStatus.RUNNING, VerificationStatus.NOT_CHECKED)
            )
            store.save_snapshot(
                snapshot(ExecutionStatus.COMPLETED, VerificationStatus.VERIFIED)
            )

            current = store.load_snapshot("execution-1")
            reconstructed = store.load("execution-1")
            store.close()

        self.assertEqual(ExecutionStatus.COMPLETED, current.execution_status)
        self.assertEqual(VerificationStatus.VERIFIED, current.verification_status)
        self.assertEqual((1,), tuple(item.sequence for item in reconstructed))

    def test_raw_content_and_private_reasoning_are_rejected(self) -> None:
        unsafe_events = (
            ExecutionEvent("execution-1", 1, "request.prepared", {"content": "secret"}),
            ExecutionEvent(
                "execution-1",
                2,
                "model.note",
                {"metadata": {"private_model_reasoning": "hidden"}},
            ),
        )
        with tempfile.TemporaryDirectory() as directory:
            store = SqliteEventStore(Path(directory) / "events.sqlite3")

            for unsafe in unsafe_events:
                with self.subTest(event_type=unsafe.event_type):
                    with self.assertRaises(ValueError):
                        store.append(unsafe)

            reconstructed = store.load("execution-1")
            store.close()

        self.assertEqual((), reconstructed)


if __name__ == "__main__":
    unittest.main()
