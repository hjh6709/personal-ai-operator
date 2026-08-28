import importlib
import unittest


def _task12_contract(requirement: str) -> None:
    importlib.import_module("pao.workflows.coding")
    raise AssertionError(f"Task 12 must satisfy: {requirement}")


class VerifiedCodingAcceptanceTest(unittest.TestCase):
    def test_scripted_fixture_completes_verified(self) -> None:
        _task12_contract("scripted fixture reaches COMPLETED + VERIFIED")

    def test_selected_worker_fixture_completes_verified(self) -> None:
        _task12_contract("selected worker fixture reaches COMPLETED + VERIFIED")

    def test_verified_result_has_all_six_current_evidence_links(self) -> None:
        _task12_contract("all six critical criteria have qualified current evidence")

    def test_verified_surface_exposes_no_later_git_or_external_effect(self) -> None:
        _task12_contract("promotion, commit, push, PR, and deploy remain unavailable")


if __name__ == "__main__":
    unittest.main()
