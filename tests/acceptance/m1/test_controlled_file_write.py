import hashlib
import tempfile
import unittest
from pathlib import Path

from pao.domain.authority import AuthorityContext, UserGrant
from pao.domain.effect import CapabilityRequest
from pao.domain.status import ExecutionStatus, VerificationStatus


def payload_digest(content: str) -> str:
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def run_controlled(
    request: CapabilityRequest,
    authority: AuthorityContext,
):
    from pao.workflows.controlled_write import run_controlled_write

    return run_controlled_write(request, authority)


class ControlledFileWriteAcceptanceTest(unittest.TestCase):
    def test_scoped_write_is_read_back_and_verified_without_redundant_wait(self) -> None:
        content = "approved content\n"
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
                execution_id="m1-controlled-write",
                current_user_grants=(
                    UserGrant(
                        operation="filesystem.write",
                        target=str(target),
                        payload_digest=payload_digest(content),
                        account=None,
                        consequences_digest="replace-local-file",
                    ),
                ),
                project_policy_refs=(),
            )

            result = run_controlled(request, authority)
            observed_content = target.read_text(encoding="utf-8")

        self.assertEqual(ExecutionStatus.COMPLETED, result.execution_status)
        self.assertEqual(VerificationStatus.VERIFIED, result.verification_status)
        self.assertEqual(content, observed_content)
        self.assertTrue(result.evidence_refs)


if __name__ == "__main__":
    unittest.main()
