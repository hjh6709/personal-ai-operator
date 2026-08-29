import os
import signal
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Mapping

from pao.domain.process import BoundedProcessResult, ProcessLimits


_ALLOWED_ENVIRONMENT_KEYS = frozenset({"PYTHONPATH"})


class BoundedProcessRunner:
    def __init__(self, trusted_root: Path) -> None:
        self._trusted_root = trusted_root.resolve()

    def run(
        self,
        argv: tuple[str, ...],
        cwd: Path,
        environment: Mapping[str, str],
        limits: ProcessLimits,
    ) -> BoundedProcessResult:
        if not argv or any(not isinstance(item, str) or not item for item in argv):
            raise ValueError("argv must contain explicit non-empty strings")
        canonical_cwd = cwd.resolve()
        if canonical_cwd != self._trusted_root and not canonical_cwd.is_relative_to(
            self._trusted_root
        ):
            raise PermissionError("cwd is outside trusted working state")
        if not canonical_cwd.is_dir():
            raise ValueError("cwd must be an existing directory")

        with tempfile.TemporaryDirectory(prefix="pao-process-home-") as directory:
            home = Path(directory)
            temporary = home / "tmp"
            temporary.mkdir()
            child_environment = {
                "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
                "HOME": str(home),
                "TMPDIR": str(temporary),
                "LANG": "C.UTF-8",
                "LC_ALL": "C.UTF-8",
            }
            child_environment.update(
                {
                    key: value
                    for key, value in environment.items()
                    if key in _ALLOWED_ENVIRONMENT_KEYS
                }
            )
            started = time.monotonic()
            process = subprocess.Popen(
                argv,
                cwd=canonical_cwd,
                env=child_environment,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                start_new_session=True,
            )
            timed_out = False
            descendants_terminated = False
            try:
                stdout, stderr = process.communicate(timeout=limits.wall_seconds)
            except subprocess.TimeoutExpired:
                timed_out = True
                descendants_terminated = True
                try:
                    os.killpg(process.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
                try:
                    stdout, stderr = process.communicate(timeout=0.5)
                except subprocess.TimeoutExpired:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    stdout, stderr = process.communicate()
            duration_ms = int((time.monotonic() - started) * 1000)

        bounded_stdout, bounded_stderr, truncated = _bounded_output(
            stdout,
            stderr,
            limits.max_output_bytes,
        )
        return BoundedProcessResult(
            argv=argv,
            cwd=str(canonical_cwd),
            exit_code=None if timed_out else process.returncode,
            stdout=bounded_stdout,
            stderr=bounded_stderr,
            timed_out=timed_out,
            output_truncated=truncated,
            descendants_terminated=descendants_terminated,
            duration_ms=duration_ms,
        )


def _bounded_output(stdout: bytes, stderr: bytes, limit: int) -> tuple[str, str, bool]:
    stdout_part = stdout[:limit]
    remaining = limit - len(stdout_part)
    stderr_part = stderr[:remaining]
    return (
        stdout_part.decode("utf-8", errors="ignore"),
        stderr_part.decode("utf-8", errors="ignore"),
        len(stdout) + len(stderr) > limit,
    )
