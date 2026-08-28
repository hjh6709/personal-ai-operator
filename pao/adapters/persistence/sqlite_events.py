import json
import sqlite3
from pathlib import Path
from typing import Mapping, cast

from pao.domain.criteria import JsonValue
from pao.domain.plan import ExecutionEvent, ExecutionSnapshot
from pao.domain.status import ExecutionStatus, VerificationStatus


_FORBIDDEN_FIELDS = {"content", "raw_content", "private_model_reasoning"}


class SqliteEventStore:
    def __init__(self, database: Path | str) -> None:
        if isinstance(database, Path):
            database.parent.mkdir(parents=True, exist_ok=True)
        self._connection = sqlite3.connect(str(database))
        self._initialize()

    def _initialize(self) -> None:
        self._connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS execution_events (
                execution_id TEXT NOT NULL,
                sequence INTEGER NOT NULL,
                event_type TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                PRIMARY KEY (execution_id, sequence)
            );
            CREATE TABLE IF NOT EXISTS execution_snapshots (
                execution_id TEXT PRIMARY KEY,
                execution_status TEXT NOT NULL,
                verification_status TEXT NOT NULL,
                spec_version INTEGER NOT NULL,
                plan_version INTEGER NOT NULL
            );
            CREATE TRIGGER IF NOT EXISTS execution_events_no_update
            BEFORE UPDATE ON execution_events
            BEGIN
                SELECT RAISE(ABORT, 'execution events are append-only');
            END;
            CREATE TRIGGER IF NOT EXISTS execution_events_no_delete
            BEFORE DELETE ON execution_events
            BEGIN
                SELECT RAISE(ABORT, 'execution events are append-only');
            END;
            """
        )
        self._connection.commit()

    def append(self, event: ExecutionEvent) -> None:
        if _contains_forbidden_field(event.payload):
            raise ValueError("audit event contains prohibited raw or private content")
        try:
            with self._connection:
                row = self._connection.execute(
                    """
                    SELECT MAX(sequence)
                    FROM execution_events
                    WHERE execution_id = ?
                    """,
                    (event.execution_id,),
                ).fetchone()
                last_sequence = row[0]
                expected_sequence = 1 if last_sequence is None else last_sequence + 1
                if event.sequence != expected_sequence:
                    raise ValueError(
                        "event sequence is not contiguous: "
                        f"expected {expected_sequence}, got {event.sequence}"
                    )
                self._connection.execute(
                    """
                    INSERT INTO execution_events
                        (execution_id, sequence, event_type, payload_json)
                    VALUES (?, ?, ?, ?)
                    """,
                    (
                        event.execution_id,
                        event.sequence,
                        event.event_type,
                        json.dumps(
                            event.payload,
                            sort_keys=True,
                            separators=(",", ":"),
                        ),
                    ),
                )
        except sqlite3.IntegrityError as error:
            raise ValueError("event sequence already exists") from error

    def load(self, execution_id: str) -> tuple[ExecutionEvent, ...]:
        rows = self._connection.execute(
            """
            SELECT sequence, event_type, payload_json
            FROM execution_events
            WHERE execution_id = ?
            ORDER BY sequence
            """,
            (execution_id,),
        ).fetchall()
        return tuple(
            ExecutionEvent(
                execution_id=execution_id,
                sequence=sequence,
                event_type=event_type,
                payload=cast(Mapping[str, JsonValue], json.loads(payload_json)),
            )
            for sequence, event_type, payload_json in rows
        )

    def save_snapshot(self, snapshot: ExecutionSnapshot) -> None:
        with self._connection:
            self._connection.execute(
                """
                INSERT INTO execution_snapshots
                    (execution_id, execution_status, verification_status,
                     spec_version, plan_version)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(execution_id) DO UPDATE SET
                    execution_status = excluded.execution_status,
                    verification_status = excluded.verification_status,
                    spec_version = excluded.spec_version,
                    plan_version = excluded.plan_version
                """,
                (
                    snapshot.execution_id,
                    snapshot.execution_status.value,
                    snapshot.verification_status.value,
                    snapshot.spec_version,
                    snapshot.plan_version,
                ),
            )

    def load_snapshot(self, execution_id: str) -> ExecutionSnapshot | None:
        row = self._connection.execute(
            """
            SELECT execution_status, verification_status, spec_version, plan_version
            FROM execution_snapshots
            WHERE execution_id = ?
            """,
            (execution_id,),
        ).fetchone()
        if row is None:
            return None
        execution_status, verification_status, spec_version, plan_version = row
        return ExecutionSnapshot(
            execution_id=execution_id,
            execution_status=ExecutionStatus(execution_status),
            verification_status=VerificationStatus(verification_status),
            spec_version=spec_version,
            plan_version=plan_version,
        )

    def close(self) -> None:
        self._connection.close()


def _contains_forbidden_field(value: object) -> bool:
    if isinstance(value, Mapping):
        return any(
            key in _FORBIDDEN_FIELDS or _contains_forbidden_field(item)
            for key, item in value.items()
        )
    if isinstance(value, (list, tuple)):
        return any(_contains_forbidden_field(item) for item in value)
    return False
