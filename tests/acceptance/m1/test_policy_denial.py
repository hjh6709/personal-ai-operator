import tempfile
import unittest
from pathlib import Path

from pao.domain.authority import AuthorityContext
from pao.domain.effect import CapabilityRequest
from pao.domain.status import ExecutionStatus, VerificationStatus


def run_controlled(
    request: CapabilityRequest,
    authority: AuthorityContext,
):
    from pao.workflows.controlled_write import run_controlled_write

    return run_controlled_write(request, authority)


class PolicyDenialAcceptanceTest(unittest.TestCase):
    def test_missing_authority_waits_without_changing_filesystem_state(self) -> None:
        original = "original\n"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            target = root / "protected.txt"
            target.write_text(original, encoding="utf-8")
            request = CapabilityRequest(
                "filesystem.write",
                str(target),
                {
                    "content": "unauthorized\n",
                    "allowed_root": str(root),
                    "account": None,
                    "consequences_digest": "replace-local-file",
                },
            )
            authority = AuthorityContext(
                execution_id="m1-missing-authority",
                current_user_grants=(),
                project_policy_refs=(),
            )

            result = run_controlled(request, authority)
            final_content = target.read_text(encoding="utf-8")

        self.assertEqual(ExecutionStatus.WAITING, result.execution_status)
        self.assertEqual(VerificationStatus.UNVERIFIED, result.verification_status)
        self.assertEqual(original, final_content)
        self.assertIn("approval", result.result_card.reason.lower())


if __name__ == "__main__":
    unittest.main()
