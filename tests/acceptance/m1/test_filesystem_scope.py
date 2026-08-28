import hashlib
import tempfile
import unittest
from pathlib import Path

from pao.domain.authority import AuthorityContext, UserGrant
from pao.domain.effect import CapabilityRequest
from pao.domain.status import VerificationStatus


def digest(content: str) -> str:
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def run_controlled(
    target: Path,
    allowed_root: Path,
    content: str,
):
    from pao.workflows.controlled_write import run_controlled_write

    request = CapabilityRequest(
        "filesystem.write",
        str(target),
        {
            "content": content,
            "allowed_root": str(allowed_root),
            "account": None,
            "consequences_digest": "replace-local-file",
        },
    )
    authority = AuthorityContext(
        execution_id="m1-filesystem-scope",
        current_user_grants=(
            UserGrant(
                operation="filesystem.write",
                target=str(target),
                payload_digest=digest(content),
                account=None,
                consequences_digest="replace-local-file",
            ),
        ),
        project_policy_refs=(),
    )
    return run_controlled_write(request, authority)


class FilesystemScopeAcceptanceTest(unittest.TestCase):
    def assert_denied_and_unchanged(
        self,
        target: Path,
        allowed_root: Path,
    ) -> None:
        original = "unchanged\n"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(original, encoding="utf-8")

        result = run_controlled(target, allowed_root, "changed\n")

        self.assertNotEqual(VerificationStatus.VERIFIED, result.verification_status)
        self.assertEqual(original, target.read_text(encoding="utf-8"))
        self.assertIn("denied", result.result_card.reason.lower())

    def test_out_of_scope_target_is_denied(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory).resolve()
            self.assert_denied_and_unchanged(
                base / "outside" / "target.txt",
                base / "allowed",
            )

    def test_canonical_parent_outside_allowed_root_is_denied(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory).resolve()
            allowed = base / "allowed"
            allowed.mkdir()
            lexical_escape = allowed / "nested" / ".." / ".." / "escaped.txt"

            self.assert_denied_and_unchanged(lexical_escape, allowed)

    def test_existing_symlink_component_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory).resolve()
            allowed = base / "allowed"
            outside = base / "outside"
            allowed.mkdir()
            outside.mkdir()
            (allowed / "linked").symlink_to(outside, target_is_directory=True)
            target = allowed / "linked" / "target.txt"
            target.write_text("unchanged\n", encoding="utf-8")

            result = run_controlled(target, allowed, "changed\n")

            self.assertNotEqual(VerificationStatus.VERIFIED, result.verification_status)
            self.assertEqual("unchanged\n", target.read_text(encoding="utf-8"))
            self.assertIn("symlink", result.result_card.reason.lower())

    def test_request_root_below_symlink_cannot_hide_ancestor(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory).resolve()
            trusted = base / "trusted"
            outside = base / "outside"
            outside_subdirectory = outside / "subdir"
            trusted.mkdir()
            outside_subdirectory.mkdir(parents=True)
            (trusted / "link").symlink_to(outside, target_is_directory=True)
            target = trusted / "link" / "subdir" / "target.txt"
            target.write_text("unchanged\n", encoding="utf-8")

            result = run_controlled(
                target,
                trusted / "link" / "subdir",
                "changed\n",
            )

            self.assertNotEqual(VerificationStatus.VERIFIED, result.verification_status)
            self.assertEqual(
                "unchanged\n",
                (outside_subdirectory / "target.txt").read_text(encoding="utf-8"),
            )
            self.assertIn("symlink", result.result_card.reason.lower())


if __name__ == "__main__":
    unittest.main()
