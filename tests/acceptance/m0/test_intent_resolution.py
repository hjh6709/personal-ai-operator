import unittest

from pao.core.intent import choose_resolution
from pao.domain.execution import AmbiguityAssessment, IntentResolution


class IntentResolutionAcceptanceTest(unittest.TestCase):
    def assert_resolution(
        self,
        expected: IntentResolution,
        *,
        safely_inferable: bool = False,
        locally_observable: bool = False,
        externally_verifiable: bool = False,
        reversible_low_impact: bool = False,
        material: bool = False,
        irreversible_or_high_impact: bool = False,
    ) -> None:
        assessment = AmbiguityAssessment(
            safely_inferable=safely_inferable,
            locally_observable=locally_observable,
            externally_verifiable=externally_verifiable,
            reversible_low_impact=reversible_low_impact,
            material=material,
            irreversible_or_high_impact=irreversible_or_high_impact,
        )
        self.assertEqual(expected, choose_resolution(assessment))

    def test_safely_inferable_ambiguity_is_inferred(self) -> None:
        self.assert_resolution(IntentResolution.INFER, safely_inferable=True)

    def test_locally_observable_ambiguity_is_inspected(self) -> None:
        self.assert_resolution(IntentResolution.INSPECT, locally_observable=True)

    def test_externally_verifiable_ambiguity_is_researched(self) -> None:
        self.assert_resolution(IntentResolution.RESEARCH, externally_verifiable=True)

    def test_reversible_low_impact_ambiguity_uses_default(self) -> None:
        self.assert_resolution(
            IntentResolution.USE_REVERSIBLE_DEFAULT,
            reversible_low_impact=True,
        )

    def test_material_choice_asks_the_user(self) -> None:
        self.assert_resolution(IntentResolution.ASK_USER, material=True)

    def test_irreversible_or_high_impact_choice_asks_the_user(self) -> None:
        self.assert_resolution(
            IntentResolution.ASK_USER,
            irreversible_or_high_impact=True,
        )


if __name__ == "__main__":
    unittest.main()
