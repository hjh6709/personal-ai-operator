from pathlib import Path
from typing import Mapping, Protocol

from pao.domain.process import BoundedProcessResult, ProcessLimits


class ProcessRunner(Protocol):
    def run(
        self,
        argv: tuple[str, ...],
        cwd: Path,
        environment: Mapping[str, str],
        limits: ProcessLimits,
    ) -> BoundedProcessResult: ...
