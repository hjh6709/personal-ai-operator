import hashlib
import tempfile
import unittest
from pathlib import Path

from pao.domain.authority import AuthorityContext, UserGrant
from pao.domain.effect import CapabilityRequest
from pao.domain.status import ExecutionStatus, VerificationStatus


def digest(content: str) -> str:
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def authority_for(
    target: Path,
    content: str,
    *,
    account: str | None = None,
) -> AuthorityContext:
    return AuthorityContext(
        execution_id="m1-approval-binding",
        current_user_grants=(
            UserGrant(
                operation="filesystem.write",
                target=str(target),
                payload_digest=digest(content),
                account=account,
                consequences_digest="replace-local-file",
            ),
        ),
        project_policy_refs=(),
    )


def request_for(
    target: Path,
    root: Path,
    content: str,
    *,
    account: str | None = None,
) -> CapabilityRequest:
    return CapabilityRequest(
        "filesystem.write",
        str(target),
        {
            "content": content,
            "allowed_root": str(root),
            "account": account,
            "consequences_digest": "replace-local-file",
        },
    )


def run_controlled(
    request: CapabilityRequest,
    authority: AuthorityContext,
):
    from pao.workflows.controlled_write import run_controlled_write

    return run_controlled_write(request, authority)


class ApprovalBindingAcceptanceTest(unittest.TestCase):
    def assert_waiting_unchanged(
        self,
        request: CapabilityRequest,
        authority: AuthorityContext,
        target: Path,
        original: str,
    ) -> None:
        result = run_controlled(request, authority)

        self.assertEqual(ExecutionStatus.WAITING, result.execution_status)
        self.assertEqual(VerificationStatus.UNVERIFIED, result.verification_status)
        self.assertEqual(original, target.read_text(encoding="utf-8"))

    def test_changed_target_invalidates_approval(self) -> None:
        content = "approved\n"
        original = "unchanged\n"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            approved = root / "approved.txt"
            changed = root / "changed.txt"
            changed.write_text(original, encoding="utf-8")

            self.assert_waiting_unchanged(
                request_for(changed, root, content),
                authority_for(approved, content),
                changed,
                original,
            )

    def test_changed_payload_invalidates_approval(self) -> None:
        original = "unchanged\n"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            target = root / "target.txt"
            target.write_text(original, encoding="utf-8")

            self.assert_waiting_unchanged(
                request_for(target, root, "changed\n"),
                authority_for(target, "approved\n"),
                target,
                original,
            )

    def test_account_scope_mismatch_invalidates_approval(self) -> None:
        content = "approved\n"
        original = "unchanged\n"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            target = root / "target.txt"
            target.write_text(original, encoding="utf-8")

            self.assert_waiting_unchanged(
                request_for(target, root, content, account="other-account"),
                authority_for(target, content, account="approved-account"),
                target,
                original,
            )


if __name__ == "__main__":
    unittest.main()
