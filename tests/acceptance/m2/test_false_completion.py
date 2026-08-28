import importlib
import unittest


def _task12_contract(requirement: str) -> None:
    importlib.import_module("pao.workflows.coding")
    raise AssertionError(f"Task 12 must satisfy: {requirement}")


class CodingFalseCompletionAcceptanceTest(unittest.TestCase):
    def test_worker_done_claim_alone_cannot_verify(self) -> None:
        _task12_contract("worker self-report is never critical outcome evidence")

    def test_successful_write_receipt_alone_cannot_verify(self) -> None:
        _task12_contract("action receipt remains process provenance")

    def test_missing_targeted_test_observation_cannot_verify(self) -> None:
        _task12_contract("targeted-test observation is required for VERIFIED")

    def test_missing_regression_observation_cannot_verify(self) -> None:
        _task12_contract("regression observation is required for VERIFIED")


if __name__ == "__main__":
    unittest.main()
