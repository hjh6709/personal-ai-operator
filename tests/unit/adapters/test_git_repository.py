import subprocess
import tempfile
import unittest
from pathlib import Path

from pao.adapters.git.repository import RepositoryRejected, inspect_repository
from pao.domain.coding import CodingFailureCode
from tests.support.git_fixture import failing_login_repository


class GitRepositoryInspectionTest(unittest.TestCase):
    def test_clean_repository_returns_root_head_and_source_fingerprint(self) -> None:
        with failing_login_repository() as repository:
            snapshot = inspect_repository(repository)

        self.assertEqual(repository, snapshot.root)
        self.assertEqual(40, len(snapshot.head))
        self.assertEqual("", snapshot.status)
        self.assertEqual(64, len(snapshot.tree_digest))

    def test_missing_non_git_and_unborn_repositories_have_distinct_codes(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            non_git = root / "plain"
            unborn = root / "unborn"
            non_git.mkdir()
            unborn.mkdir()
            subprocess.run(
                ("git", "init", "--quiet", str(unborn)),
                check=True,
                capture_output=True,
            )
            cases = (
                (root / "missing", CodingFailureCode.REPOSITORY_MISSING),
                (non_git, CodingFailureCode.NOT_GIT_REPOSITORY),
                (unborn, CodingFailureCode.UNBORN_HEAD),
            )
            for path, code in cases:
                with self.subTest(path=path):
                    with self.assertRaises(RepositoryRejected) as caught:
                        inspect_repository(path)
                    self.assertEqual(code, caught.exception.code)

    def test_symlink_repository_path_is_rejected(self) -> None:
        with failing_login_repository() as repository:
            link = repository.parent / "repository-link"
            link.symlink_to(repository, target_is_directory=True)

            with self.assertRaises(RepositoryRejected) as caught:
                inspect_repository(link)

        self.assertEqual(CodingFailureCode.REPOSITORY_SYMLINK, caught.exception.code)

    def test_dirty_tracked_and_untracked_state_are_rejected_without_repair(self) -> None:
        for state in ("tracked", "untracked"):
            with self.subTest(state=state):
                with failing_login_repository() as repository:
                    before_head = subprocess.run(
                        ("git", "-C", str(repository), "rev-parse", "HEAD"),
                        check=True,
                        capture_output=True,
                        text=True,
                    ).stdout.strip()
                    if state == "tracked":
                        (repository / "login.py").write_text("user change\n", encoding="utf-8")
                    else:
                        (repository / "notes.txt").write_text("user note\n", encoding="utf-8")

                    with self.assertRaises(RepositoryRejected) as caught:
                        inspect_repository(repository)

                    after_head = subprocess.run(
                        ("git", "-C", str(repository), "rev-parse", "HEAD"),
                        check=True,
                        capture_output=True,
                        text=True,
                    ).stdout.strip()
                    content_exists = (
                        (repository / "login.py").read_text(encoding="utf-8") == "user change\n"
                        if state == "tracked"
                        else (repository / "notes.txt").read_text(encoding="utf-8") == "user note\n"
                    )

                self.assertEqual(CodingFailureCode.SOURCE_DIRTY, caught.exception.code)
                self.assertEqual(before_head, after_head)
                self.assertTrue(content_exists)


if __name__ == "__main__":
    unittest.main()
