import os
import subprocess
import tempfile
from pathlib import Path


_FIXED_CONFIG = (
    "-c",
    "core.hooksPath=/dev/null",
    "-c",
    "core.fsmonitor=false",
    "-c",
    "diff.external=",
    "-c",
    "credential.helper=",
)


def run_git(
    repository: Path,
    args: tuple[str, ...],
    *,
    timeout_seconds: float = 10,
) -> subprocess.CompletedProcess[str]:
    with tempfile.TemporaryDirectory(prefix="pao-git-home-") as directory:
        home = Path(directory)
        environment = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "HOME": str(home),
            "XDG_CONFIG_HOME": str(home / ".config"),
            "LANG": "C.UTF-8",
            "LC_ALL": "C.UTF-8",
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": str(home / "empty-gitconfig"),
            "GIT_TERMINAL_PROMPT": "0",
            "GIT_ASKPASS": "/usr/bin/false",
            "GIT_PAGER": "cat",
            "GIT_EDITOR": "/usr/bin/false",
        }
        (home / "empty-gitconfig").touch()
        return subprocess.run(
            ("git", *_FIXED_CONFIG, "--no-pager", "-C", str(repository), *args),
            check=False,
            capture_output=True,
            text=True,
            env=environment,
            timeout=timeout_seconds,
        )
