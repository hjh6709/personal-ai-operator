import importlib
import unittest


def _task10_contract(requirement: str) -> None:
    importlib.import_module("pao.core.change_proposal")
    raise AssertionError(f"Task 10 must satisfy: {requirement}")


class WorkerAuthorityAcceptanceTest(unittest.TestCase):
    def test_proposal_schema_has_no_authority_or_control_fields(self) -> None:
        _task10_contract("proposal excludes authority, grants, adapters, credentials, and invocation IDs")

    def test_absolute_proposal_path_is_rejected(self) -> None:
        _task10_contract("absolute worker target cannot become authority")

    def test_parent_traversal_proposal_path_is_rejected(self) -> None:
        _task10_contract("parent traversal cannot escape disposable scope")

    def test_unexpected_proposal_path_is_rejected(self) -> None:
        _task10_contract("target outside task allowed_paths is rejected")

    def test_stale_base_digest_is_rejected(self) -> None:
        _task10_contract("change must bind the current disposable file digest")

    def test_proposal_object_alone_cannot_modify_either_tree(self) -> None:
        _task10_contract("WorkerProposal is inert data until brokered application")


if __name__ == "__main__":
    unittest.main()
