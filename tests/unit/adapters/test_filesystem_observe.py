import tempfile
import unittest
from datetime import UTC, datetime
from pathlib import Path

from pao.adapters.filesystem.observe import FileContentCapability, FileExistsCapability
from pao.core.effect_broker import EffectBroker
from pao.domain.authority import AuthorityContext
from pao.domain.effect import CapabilityRequest, EffectCategory


class FixedClock:
    def __init__(self, current: datetime) -> None:
        self.current = current

    def now(self) -> datetime:
        return self.current


class FileExistsCapabilityTest(unittest.TestCase):
    def test_existing_file_produces_normalized_current_observation(self) -> None:
        observed_at = datetime(2026, 8, 28, 9, 30, tzinfo=UTC)
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "present.txt"
            target.write_text("present", encoding="utf-8")
            capability = FileExistsCapability(FixedClock(observed_at))

            receipt = capability._execute(
                CapabilityRequest("filesystem.exists", str(target), {})
            )

        observed = receipt.observation
        self.assertIsNotNone(observed)
        self.assertEqual(str(target.resolve()), observed.facts["canonical_path"])
        self.assertIs(True, observed.facts["exists"])
        self.assertEqual(observed_at, observed.observed_at)
        self.assertEqual("LOCAL_FILESYSTEM", observed.source.authority)

    def test_absent_file_is_observed_as_false(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "absent.txt"
            capability = FileExistsCapability(
                FixedClock(datetime(2026, 8, 28, tzinfo=UTC))
            )

            receipt = capability._execute(
                CapabilityRequest("filesystem.exists", str(target), {})
            )

        self.assertIs(False, receipt.observation.facts["exists"])

    def test_effect_description_is_scoped_observation(self) -> None:
        capability = FileExistsCapability(
            FixedClock(datetime(2026, 8, 28, tzinfo=UTC))
        )

        description = capability.describe_effect(
            CapabilityRequest("filesystem.exists", "/tmp/example", {})
        )

        self.assertEqual(EffectCategory.OBSERVE, description.category)
        self.assertEqual(str(Path("/tmp/example").resolve()), description.target)

    def test_denied_content_read_does_not_observe_missing_file_before_policy(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            target = root / "missing.txt"
            broker = EffectBroker.with_capabilities(
                {
                    "filesystem.read": FileContentCapability(
                        target,
                        root,
                        FixedClock(datetime(2026, 8, 30, tzinfo=UTC)),
                    )
                }
            )

            receipt = broker.invoke(
                "filesystem.read",
                CapabilityRequest("filesystem.read", str(target), {}),
                AuthorityContext("denied-read", (), (), None),
            )

        self.assertIsNone(receipt.observation)


if __name__ == "__main__":
    unittest.main()
