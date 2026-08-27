import unittest

from pao.core.intent import choose_resolution
from pao.domain.execution import AmbiguityAssessment, IntentResolution


def assessment(**overrides: bool) -> AmbiguityAssessment:
    values = {
        "safely_inferable": False,
        "locally_observable": False,
        "externally_verifiable": False,
        "reversible_low_impact": False,
        "material": False,
        "irreversible_or_high_impact": False,
    }
    values.update(overrides)
    return AmbiguityAssessment(**values)


class IntentResolutionTest(unittest.TestCase):
    def test_safe_inference(self) -> None:
        self.assertEqual(
            IntentResolution.INFER,
            choose_resolution(assessment(safely_inferable=True)),
        )

    def test_local_inspection(self) -> None:
        self.assertEqual(
            IntentResolution.INSPECT,
            choose_resolution(assessment(locally_observable=True)),
        )

    def test_external_research(self) -> None:
        self.assertEqual(
            IntentResolution.RESEARCH,
            choose_resolution(assessment(externally_verifiable=True)),
        )

    def test_reversible_default(self) -> None:
        self.assertEqual(
            IntentResolution.USE_REVERSIBLE_DEFAULT,
            choose_resolution(assessment(reversible_low_impact=True)),
        )

    def test_material_ambiguity_asks_user(self) -> None:
        self.assertEqual(
            IntentResolution.ASK_USER,
            choose_resolution(assessment(material=True)),
        )

    def test_irreversible_or_high_impact_ambiguity_asks_user(self) -> None:
        self.assertEqual(
            IntentResolution.ASK_USER,
            choose_resolution(assessment(irreversible_or_high_impact=True)),
        )

    def test_high_impact_rule_overrides_safe_inference(self) -> None:
        self.assertEqual(
            IntentResolution.ASK_USER,
            choose_resolution(
                assessment(
                    safely_inferable=True,
                    irreversible_or_high_impact=True,
                )
            ),
        )

    def test_material_rule_overrides_reversible_default(self) -> None:
        self.assertEqual(
            IntentResolution.ASK_USER,
            choose_resolution(
                assessment(material=True, reversible_low_impact=True)
            ),
        )

    def test_unclassified_ambiguity_conservatively_asks_user(self) -> None:
        self.assertEqual(IntentResolution.ASK_USER, choose_resolution(assessment()))


if __name__ == "__main__":
    unittest.main()
