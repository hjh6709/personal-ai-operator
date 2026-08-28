import hashlib
import os
import shutil
import subprocess
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


FIXTURE_ROOT = (
    Path(__file__).parents[1] / "fixtures" / "repos" / "failing_login"
).resolve()


def _git_environment(home: Path) -> dict[str, str]:
    return {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": str(home),
        "XDG_CONFIG_HOME": str(home / ".config"),
        "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": str(home / "empty-gitconfig"),
        "GIT_TERMINAL_PROMPT": "0",
    }


def _git(repo: Path, home: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ("git", "-c", "core.hooksPath=/dev/null", "-C", str(repo), *args),
        check=True,
        capture_output=True,
        text=True,
        env=_git_environment(home),
    )


@contextmanager
def failing_login_repository() -> Iterator[Path]:
    with tempfile.TemporaryDirectory(prefix="pao-m2-fixture-") as directory:
        root = Path(directory).resolve()
        repo = root / "repo"
        home = root / "home"
        shutil.copytree(
            FIXTURE_ROOT,
            repo,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
        )
        home.mkdir()
        (home / "empty-gitconfig").touch()
        _git(repo, home, "init", "--quiet")
        _git(repo, home, "config", "user.name", "M2 Fixture")
        _git(repo, home, "config", "user.email", "m2-fixture@example.invalid")
        _git(repo, home, "add", "login.py", "tests")
        _git(repo, home, "commit", "--quiet", "-m", "broken login fixture")
        yield repo


def regular_tree_digest(root: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(root.rglob("*")):
        if ".git" in path.parts or not path.is_file() or path.is_symlink():
            continue
        relative = path.relative_to(root).as_posix().encode("utf-8")
        digest.update(len(relative).to_bytes(8, "big"))
        digest.update(relative)
        content = path.read_bytes()
        digest.update(len(content).to_bytes(8, "big"))
        digest.update(content)
    return digest.hexdigest()
