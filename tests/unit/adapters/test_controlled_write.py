import hashlib
import stat
import tempfile
import unittest
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

from pao.adapters.filesystem.mutate import ControlledFileWriter, MutationDenied
from pao.core.condition_evaluator import evidence_from_observation
from pao.core.verification import verify
from pao.domain.criteria import (
    ExpectedOutcome,
    ObservableCondition,
    SuccessCriterion,
    VerificationMethod,
)
from pao.domain.effect import CapabilityRequest, EffectCategory
from pao.domain.execution import ExecutionSpec, ResourceLimits
from pao.domain.status import VerificationStatus


class FixedClock:
    def now(self) -> datetime:
        return datetime(2026, 8, 28, 12, 0, tzinfo=UTC)


def digest(content: str) -> str:
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def request(target: Path, root: Path, content: str) -> CapabilityRequest:
    return CapabilityRequest(
        "filesystem.write",
        str(target),
        {
            "content": content,
            "allowed_root": str(root),
            "account": None,
            "consequences_digest": "replace-local-file",
        },
    )


def spec_for(expected_digest: str) -> tuple[ExecutionSpec, SuccessCriterion]:
    criterion = SuccessCriterion(
        id="file-content-matches",
        description="The file contains the requested content",
        critical=True,
        outcome_id="file-content-written",
        observable_condition=ObservableCondition(
            source_kind="LOCAL_FILESYSTEM",
            fact_key="content_sha256",
            operator="equals",
            expected_value=expected_digest,
        ),
        required_method=VerificationMethod.DIRECT_OBSERVATION,
    )
    spec = ExecutionSpec(
        id="m1-write-spec",
        goal="Write and verify file content",
        expected_outcome=ExpectedOutcome(
            "file-content-written",
            "The requested content is present",
        ),
        success_criteria=(criterion,),
        constraints=(),
        resource_limits=ResourceLimits(1, 0, 5.0, 1.0),
        version=1,
    )
    return spec, criterion


class ControlledFileWriterTest(unittest.TestCase):
    def test_description_binds_canonical_target_and_material_fields(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            target = root / "result.txt"
            writer = ControlledFileWriter(
                trusted_targets=(target,),
                trusted_roots=(root,),
                clock=FixedClock(),
            )

            description = writer.describe_effect(request(target, root, "content\n"))

        self.assertEqual(EffectCategory.MUTATE, description.category)
        self.assertEqual(str(target.resolve()), description.target)
        self.assertEqual(digest("content\n"), description.payload_digest)
        self.assertIsNone(description.account)
        self.assertEqual("replace-local-file", description.consequences_digest)

    def test_atomic_replace_returns_fresh_readback_observation(self) -> None:
        original = "original\n"
        intended = "replacement\n"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            target = root / "result.txt"
            target.write_text(original, encoding="utf-8")
            original_inode = target.stat().st_ino
            writer = ControlledFileWriter(
                trusted_targets=(target,),
                trusted_roots=(root,),
                clock=FixedClock(),
            )

            receipt = writer._execute(request(target, root, intended))

            final_content = target.read_text(encoding="utf-8")
            final_inode = target.stat().st_ino
            temporary_files = tuple(root.glob(".pao-write-*"))

        self.assertTrue(receipt.committed)
        self.assertEqual(intended, final_content)
        self.assertNotEqual(original_inode, final_inode)
        self.assertEqual((), temporary_files)
        self.assertEqual(digest(intended), receipt.observation.facts["content_sha256"])
        self.assertEqual("LOCAL_FILESYSTEM", receipt.observation.source.authority)

    def test_existing_file_mode_is_preserved_and_content_is_verified(self) -> None:
        intended = "replacement\n"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            target = root / "script.sh"
            target.write_text("original\n", encoding="utf-8")
            target.chmod(0o755)
            writer = ControlledFileWriter(
                trusted_targets=(target,),
                trusted_roots=(root,),
                clock=FixedClock(),
            )

            receipt = writer._execute(request(target, root, intended))
            spec, criterion = spec_for(digest(intended))
            item = evidence_from_observation(
                criterion,
                receipt.observation,
                evidence_id="mode-preserving-readback",
                producer="controlled-file-writer",
                scope=spec.id,
            )
            report = verify(spec, (item,))

            final_mode = stat.S_IMODE(target.stat().st_mode)
            final_content = target.read_text(encoding="utf-8")

        self.assertEqual(0o755, final_mode)
        self.assertEqual(intended, final_content)
        self.assertEqual(VerificationStatus.VERIFIED, report.status)

    def test_new_file_retains_secure_default_mode(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            target = root / "new.txt"
            writer = ControlledFileWriter(
                trusted_targets=(target,),
                trusted_roots=(root,),
                clock=FixedClock(),
            )

            writer._execute(request(target, root, "new content\n"))
            final_mode = stat.S_IMODE(target.stat().st_mode)

        self.assertEqual(0o600, final_mode)

    def test_mode_preservation_failure_does_not_replace_existing_file(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            target = root / "script.sh"
            target.write_text("original\n", encoding="utf-8")
            target.chmod(0o755)
            writer = ControlledFileWriter(
                trusted_targets=(target,),
                trusted_roots=(root,),
                clock=FixedClock(),
            )

            with patch(
                "pao.adapters.filesystem.mutate.os.fchmod",
                side_effect=OSError("mode preservation failed"),
            ):
                with self.assertRaisesRegex(OSError, "mode preservation failed"):
                    writer._execute(request(target, root, "replacement\n"))

            final_content = target.read_text(encoding="utf-8")
            temporary_files = tuple(root.glob(".pao-write-*"))

        self.assertEqual("original\n", final_content)
        self.assertEqual((), temporary_files)

    def test_target_outside_trusted_scope_is_denied_before_change(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory).resolve()
            trusted = base / "trusted"
            outside = base / "outside"
            trusted.mkdir()
            outside.mkdir()
            target = outside / "result.txt"
            target.write_text("original\n", encoding="utf-8")
            writer = ControlledFileWriter(
                trusted_targets=(target,),
                trusted_roots=(trusted,),
                clock=FixedClock(),
            )

            with self.assertRaisesRegex(MutationDenied, "trusted scope"):
                writer._execute(request(target, outside, "changed\n"))

            final_content = target.read_text(encoding="utf-8")

        self.assertEqual("original\n", final_content)

    def test_request_root_can_narrow_but_not_escape_target_scope(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            narrower = root / "narrower"
            narrower.mkdir()
            target = root / "result.txt"
            target.write_text("original\n", encoding="utf-8")
            writer = ControlledFileWriter(
                trusted_targets=(target,),
                trusted_roots=(root,),
                clock=FixedClock(),
            )

            with self.assertRaisesRegex(MutationDenied, "request scope"):
                writer._execute(request(target, narrower, "changed\n"))

            final_content = target.read_text(encoding="utf-8")

        self.assertEqual("original\n", final_content)

    def test_existing_symlink_component_is_denied_before_change(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory).resolve()
            trusted = base / "trusted"
            outside = base / "outside"
            trusted.mkdir()
            outside.mkdir()
            (trusted / "linked").symlink_to(outside, target_is_directory=True)
            target = trusted / "linked" / "result.txt"
            target.write_text("original\n", encoding="utf-8")
            writer = ControlledFileWriter(
                trusted_targets=(target,),
                trusted_roots=(trusted,),
                clock=FixedClock(),
            )

            with self.assertRaisesRegex(MutationDenied, "symlink"):
                writer._execute(request(target, trusted, "changed\n"))

            final_content = target.read_text(encoding="utf-8")

        self.assertEqual("original\n", final_content)

    def test_write_receipt_without_readback_evidence_cannot_verify(self) -> None:
        spec, _ = spec_for(digest("intended\n"))

        report = verify(spec, ())

        self.assertEqual(VerificationStatus.UNVERIFIED, report.status)

    def test_mismatched_readback_observation_violates_critical_criterion(self) -> None:
        intended = "intended\n"
        actual_readback = b"different\n"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            target = root / "result.txt"
            writer = ControlledFileWriter(
                trusted_targets=(target,),
                trusted_roots=(root,),
                clock=FixedClock(),
                readback=lambda _: actual_readback,
            )
            receipt = writer._execute(request(target, root, intended))
            spec, criterion = spec_for(digest(intended))
            item = evidence_from_observation(
                criterion,
                receipt.observation,
                evidence_id="readback-evidence",
                producer="controlled-file-writer",
                scope=spec.id,
            )

            report = verify(spec, (item,))

        self.assertEqual(VerificationStatus.VIOLATED, report.status)
        self.assertEqual(
            digest(actual_readback.decode("utf-8")),
            receipt.observation.facts["content_sha256"],
        )


if __name__ == "__main__":
    unittest.main()
