import importlib
import unittest


def _task9_contract(requirement: str) -> None:
    importlib.import_module("pao.adapters.git.repository")
    raise AssertionError(f"Task 9 must satisfy: {requirement}")


class RepositoryPreconditionAcceptanceTest(unittest.TestCase):
    def test_missing_repository_is_rejected_before_disposable_mutation(self) -> None:
        _task9_contract("missing repository is REPOSITORY_MISSING")

    def test_non_git_directory_is_rejected_before_disposable_mutation(self) -> None:
        _task9_contract("non-Git directory is NOT_GIT_REPOSITORY")

    def test_unborn_head_is_rejected_before_disposable_mutation(self) -> None:
        _task9_contract("unborn HEAD is UNBORN_HEAD")

    def test_symlink_repository_path_is_rejected_before_disposable_mutation(self) -> None:
        _task9_contract("repository path with a symlink component is rejected")

    def test_dirty_tracked_source_is_rejected_before_disposable_mutation(self) -> None:
        _task9_contract("dirty tracked source is SOURCE_DIRTY")

    def test_untracked_source_is_rejected_before_disposable_mutation(self) -> None:
        _task9_contract("untracked source is SOURCE_DIRTY")


if __name__ == "__main__":
    unittest.main()
