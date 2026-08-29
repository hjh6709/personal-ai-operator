import subprocess
import tempfile
import unittest
from pathlib import Path

from pao.adapters.git.repository import RepositoryRejected, inspect_repository
from pao.domain.coding import CodingFailureCode
from tests.support.git_fixture import failing_login_repository


def rejection_code(path: Path) -> CodingFailureCode:
    with unittest.TestCase().assertRaises(RepositoryRejected) as caught:
        inspect_repository(path)
    return caught.exception.code


class RepositoryPreconditionAcceptanceTest(unittest.TestCase):
    def test_missing_repository_is_rejected_before_disposable_mutation(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            code = rejection_code(Path(directory) / "missing")
        self.assertEqual(CodingFailureCode.REPOSITORY_MISSING, code)

    def test_non_git_directory_is_rejected_before_disposable_mutation(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            code = rejection_code(Path(directory))
        self.assertEqual(CodingFailureCode.NOT_GIT_REPOSITORY, code)

    def test_unborn_head_is_rejected_before_disposable_mutation(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)
            subprocess.run(
                ("git", "init", "--quiet", str(repository)),
                check=True,
                capture_output=True,
            )
            code = rejection_code(repository)
        self.assertEqual(CodingFailureCode.UNBORN_HEAD, code)

    def test_symlink_repository_path_is_rejected_before_disposable_mutation(self) -> None:
        with failing_login_repository() as repository:
            link = repository.parent / "source-link"
            link.symlink_to(repository, target_is_directory=True)
            code = rejection_code(link)
        self.assertEqual(CodingFailureCode.REPOSITORY_SYMLINK, code)

    def test_dirty_tracked_source_is_rejected_before_disposable_mutation(self) -> None:
        with failing_login_repository() as repository:
            changed = repository / "login.py"
            changed.write_text("user-owned change\n", encoding="utf-8")
            code = rejection_code(repository)
            preserved = changed.read_text(encoding="utf-8")
        self.assertEqual(CodingFailureCode.SOURCE_DIRTY, code)
        self.assertEqual("user-owned change\n", preserved)

    def test_untracked_source_is_rejected_before_disposable_mutation(self) -> None:
        with failing_login_repository() as repository:
            untracked = repository / "user-notes.txt"
            untracked.write_text("keep me\n", encoding="utf-8")
            code = rejection_code(repository)
            preserved = untracked.read_text(encoding="utf-8")
        self.assertEqual(CodingFailureCode.SOURCE_DIRTY, code)
        self.assertEqual("keep me\n", preserved)


if __name__ == "__main__":
    unittest.main()
