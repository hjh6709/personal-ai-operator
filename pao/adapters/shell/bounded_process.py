import os
import selectors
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
            try:
                stdout, stderr, timed_out, overflow = _collect_bounded_output(
                    process,
                    limits,
                    started,
                )
            except Exception:
                _terminate_process_group(process)
                raise
            descendants_terminated = timed_out or overflow
            if descendants_terminated:
                _terminate_process_group(process)
            else:
                process.wait()
            duration_ms = int((time.monotonic() - started) * 1000)

        return BoundedProcessResult(
            argv=argv,
            cwd=str(canonical_cwd),
            exit_code=None if descendants_terminated else process.returncode,
            stdout=stdout.decode("utf-8", errors="ignore"),
            stderr=stderr.decode("utf-8", errors="ignore"),
            timed_out=timed_out,
            output_truncated=overflow,
            descendants_terminated=descendants_terminated,
            duration_ms=duration_ms,
        )


def _collect_bounded_output(
    process: subprocess.Popen[bytes],
    limits: ProcessLimits,
    started: float,
) -> tuple[bytes, bytes, bool, bool]:
    if process.stdout is None or process.stderr is None:
        raise RuntimeError("managed process pipes are unavailable")
    retained = {"stdout": bytearray(), "stderr": bytearray()}
    total = 0
    timed_out = False
    overflow = False
    selector = selectors.DefaultSelector()
    selector.register(process.stdout, selectors.EVENT_READ, "stdout")
    selector.register(process.stderr, selectors.EVENT_READ, "stderr")
    deadline = started + limits.wall_seconds
    try:
        while selector.get_map():
            remaining_time = deadline - time.monotonic()
            if remaining_time <= 0:
                timed_out = True
                break
            events = selector.select(remaining_time)
            if not events:
                timed_out = True
                break
            for key, _ in events:
                remaining_bytes = limits.max_output_bytes - total
                chunk = os.read(key.fd, min(65_536, remaining_bytes + 1))
                if not chunk:
                    selector.unregister(key.fileobj)
                    continue
                retained_count = min(len(chunk), remaining_bytes)
                retained[key.data].extend(chunk[:retained_count])
                total += retained_count
                if len(chunk) > retained_count:
                    overflow = True
                    break
            if overflow:
                break
    finally:
        selector.close()
        process.stdout.close()
        process.stderr.close()
    return bytes(retained["stdout"]), bytes(retained["stderr"]), timed_out, overflow


def _terminate_process_group(process: subprocess.Popen[bytes]) -> None:
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    try:
        process.wait(timeout=0.2)
    except subprocess.TimeoutExpired:
        pass
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    try:
        process.wait(timeout=0.5)
    except subprocess.TimeoutExpired as error:
        raise RuntimeError("managed process group did not terminate") from error
