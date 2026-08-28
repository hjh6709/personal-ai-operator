import hashlib
import os
import tempfile
import unittest
from pathlib import Path

from pao.adapters.persistence.sqlite_events import SqliteEventStore
from pao.domain.authority import AuthorityContext, ProjectPolicy, UserGrant
from pao.domain.effect import CapabilityRequest
from pao.domain.status import ExecutionStatus, VerificationStatus
from pao.workflows.controlled_write import (
    DEFAULT_EVENT_DATABASE,
    run_controlled_write,
)


class ControlledWriteWorkflowAuditTest(unittest.TestCase):
    def test_success_reconstructs_ordered_safe_audit_and_current_snapshot(self) -> None:
        content = "audited content\n"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            target = root / "result.txt"
            request = CapabilityRequest(
                "filesystem.write",
                str(target),
                {
                    "content": content,
                    "allowed_root": str(root),
                    "account": None,
                    "consequences_digest": "replace-local-file",
                },
            )
            authority = AuthorityContext(
                execution_id="m1-audit-workflow",
                current_user_grants=(
                    UserGrant(
                        operation="filesystem.write",
                        target=str(target),
                        payload_digest=hashlib.sha256(
                            content.encode("utf-8")
                        ).hexdigest(),
                        account=None,
                        consequences_digest="replace-local-file",
                    ),
                ),
                project_policy_refs=(),
                project_policy=ProjectPolicy(filesystem_roots=(str(root),)),
            )
            previous_directory = Path.cwd()
            try:
                os.chdir(root)
                result = run_controlled_write(request, authority)
                store = SqliteEventStore(DEFAULT_EVENT_DATABASE)
                events = store.load(authority.execution_id)
                current = store.load_snapshot(authority.execution_id)
                store.close()
            finally:
                os.chdir(previous_directory)

        self.assertEqual(ExecutionStatus.COMPLETED, result.execution_status)
        self.assertEqual(VerificationStatus.VERIFIED, result.verification_status)
        self.assertEqual(
            (
                "request.prepared",
                "policy.decided",
                "effect.received",
                "readback.observed",
                "verification.result",
            ),
            tuple(event.event_type for event in events),
        )
        self.assertNotIn(content, repr(events))
        self.assertEqual(ExecutionStatus.COMPLETED, current.execution_status)
        self.assertEqual(VerificationStatus.VERIFIED, current.verification_status)


if __name__ == "__main__":
    unittest.main()
