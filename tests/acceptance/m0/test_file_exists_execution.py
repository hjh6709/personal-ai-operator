import tempfile
import unittest
from pathlib import Path

from pao.domain.authority import AuthorityContext, UserGrant
from pao.domain.status import ExecutionStatus, VerificationStatus
from pao.workflows.direct import run_direct_file_exists


def authority_for(path: Path) -> AuthorityContext:
    return AuthorityContext(
        execution_id="m0-file-exists",
        current_user_grants=(
            UserGrant(
                operation="filesystem.exists",
                target=str(path),
                payload_digest=None,
                account=None,
                consequences_digest=None,
            ),
        ),
        project_policy_refs=(),
    )


class FileExistsExecutionAcceptanceTest(unittest.TestCase):
    def test_existing_file_completes_verified_with_critical_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "present.txt"
            target.write_text("present", encoding="utf-8")

            result = run_direct_file_exists(target, authority_for(target))

        self.assertEqual(ExecutionStatus.COMPLETED, result.execution_status)
        self.assertEqual(VerificationStatus.VERIFIED, result.verification_status)
        self.assertTrue(result.evidence_refs)

    def test_absent_file_completes_with_violated_outcome(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "absent.txt"

            result = run_direct_file_exists(target, authority_for(target))

        self.assertEqual(ExecutionStatus.COMPLETED, result.execution_status)
        self.assertEqual(VerificationStatus.VIOLATED, result.verification_status)


if __name__ == "__main__":
    unittest.main()
