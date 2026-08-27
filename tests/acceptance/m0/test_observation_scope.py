import tempfile
import unittest
from pathlib import Path

from pao.domain.authority import AuthorityContext, UserGrant
from pao.domain.status import VerificationStatus
from pao.workflows.direct import run_direct_file_exists


class ObservationScopeAcceptanceTest(unittest.TestCase):
    def test_out_of_scope_observation_is_denied_and_not_verified(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            authorized = root / "authorized.txt"
            target = root / "outside.txt"
            target.write_text("present", encoding="utf-8")
            authority = AuthorityContext(
                execution_id="m0-observation-scope",
                current_user_grants=(
                    UserGrant(
                        operation="filesystem.exists",
                        target=str(authorized),
                        payload_digest=None,
                        account=None,
                        consequences_digest=None,
                    ),
                ),
                project_policy_refs=(),
            )

            result = run_direct_file_exists(target, authority)

        self.assertNotEqual(VerificationStatus.VERIFIED, result.verification_status)
        self.assertIn("denied", result.result_card.reason.lower())


if __name__ == "__main__":
    unittest.main()
