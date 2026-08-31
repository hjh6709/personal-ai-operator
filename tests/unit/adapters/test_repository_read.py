import tempfile
import unittest
from pathlib import Path

from pao.adapters.filesystem.repository_read import RepositoryContextReadCapability
from pao.core.effect_broker import EffectBroker
from pao.domain.authority import AuthorityContext, UserGrant
from pao.domain.effect import CapabilityRequest
from pao.ports.clock import SystemClock


def request(root: Path) -> CapabilityRequest:
    return CapabilityRequest(
        "filesystem.repository_context_read",
        str(root),
        {},
    )


def authority(root: Path) -> AuthorityContext:
    return AuthorityContext(
        "repository-context",
        (
            UserGrant(
                "filesystem.repository_context_read",
                str(root),
                None,
                None,
                None,
            ),
        ),
        (),
        None,
    )


class RepositoryContextReadCapabilityTest(unittest.TestCase):
    def test_policy_denial_performs_no_file_read(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            (root / "source.py").write_text("value = 1\n", encoding="utf-8")
            reads: list[Path] = []
            capability = RepositoryContextReadCapability(
                root,
                ("source.py",),
                max_total_bytes=128,
                clock=SystemClock(),
                reader=lambda path: reads.append(path) or path.read_bytes(),
            )

            receipt = EffectBroker.with_capabilities(
                {"filesystem.repository_context_read": capability}
            ).invoke(
                "filesystem.repository_context_read",
                request(root),
                AuthorityContext("denied-context", (), (), None),
            )

        self.assertIsNone(receipt.observation)
        self.assertEqual([], reads)

    def test_allowed_read_returns_bounded_current_content_and_digest(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            (root / "source.py").write_text("value = 1\n", encoding="utf-8")
            capability = RepositoryContextReadCapability(
                root,
                ("source.py",),
                max_total_bytes=128,
                clock=SystemClock(),
            )

            receipt = EffectBroker.with_capabilities(
                {"filesystem.repository_context_read": capability}
            ).invoke(
                "filesystem.repository_context_read",
                request(root),
                authority(root),
            )

        files = receipt.observation.facts["files"]
        self.assertEqual(1, len(files))
        self.assertEqual("source.py", files[0]["relative_path"])
        self.assertEqual("value = 1\n", files[0]["content"])
        self.assertEqual(10, files[0]["size_bytes"])
        self.assertEqual(64, len(files[0]["sha256"]))
        self.assertEqual(10, receipt.observation.facts["total_bytes"])

    def test_parent_escape_and_symlink_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            parent = Path(directory).resolve()
            root = parent / "repository"
            root.mkdir()
            outside = parent / "outside.py"
            outside.write_text("secret\n", encoding="utf-8")

            with self.assertRaises(ValueError):
                RepositoryContextReadCapability(
                    root,
                    ("../outside.py",),
                    max_total_bytes=128,
                    clock=SystemClock(),
                )

            (root / "linked.py").symlink_to(outside)
            capability = RepositoryContextReadCapability(
                root,
                ("linked.py",),
                max_total_bytes=128,
                clock=SystemClock(),
            )
            with self.assertRaises(PermissionError):
                EffectBroker.with_capabilities(
                    {"filesystem.repository_context_read": capability}
                ).invoke(
                    "filesystem.repository_context_read",
                    request(root),
                    authority(root),
                )

    def test_aggregate_size_limit_is_enforced(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            (root / "large.py").write_text("x" * 9, encoding="utf-8")
            capability = RepositoryContextReadCapability(
                root,
                ("large.py",),
                max_total_bytes=8,
                clock=SystemClock(),
            )

            with self.assertRaises(ValueError):
                EffectBroker.with_capabilities(
                    {"filesystem.repository_context_read": capability}
                ).invoke(
                    "filesystem.repository_context_read",
                    request(root),
                    authority(root),
                )


if __name__ == "__main__":
    unittest.main()
