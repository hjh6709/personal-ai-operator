from dataclasses import dataclass


@dataclass(frozen=True)
class ProcessLimits:
    wall_seconds: float
    max_output_bytes: int

    def __post_init__(self) -> None:
        if self.wall_seconds <= 0 or self.max_output_bytes <= 0:
            raise ValueError("process limits must be positive")


@dataclass(frozen=True)
class BoundedProcessResult:
    argv: tuple[str, ...]
    cwd: str
    exit_code: int | None
    stdout: str
    stderr: str
    timed_out: bool
    output_truncated: bool
    descendants_terminated: bool
    duration_ms: int
