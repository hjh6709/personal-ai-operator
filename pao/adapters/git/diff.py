import hashlib
from pathlib import Path, PurePosixPath
from uuid import uuid4

from pao.adapters.git._local import run_git
from pao.domain.effect import (
    CapabilityReceipt,
    CapabilityRequest,
    EffectCategory,
    EffectDescription,
    Externality,
    PaidCostClass,
    ResourceCost,
    Reversibility,
)
from pao.domain.observation import Observation, SourceRef
from pao.ports.clock import Clock


class GitDiffCapability:
    def __init__(self, working_root: Path, clock: Clock) -> None:
        self._working_root = working_root.resolve()
        self._clock = clock

    def describe_effect(self, request: CapabilityRequest) -> EffectDescription:
        self._validate_request(request)
        return EffectDescription(
            operation="git.diff",
            target=str(self._working_root),
            category=EffectCategory.OBSERVE,
            reversibility=Reversibility.REVERSIBLE,
            externality=Externality.WORKING_STATE,
            sensitive_data=False,
            resource_cost=ResourceCost(1.0),
            payload_digest="empty-payload",
            target_identity_digest=None,
            paid_cost_class=PaidCostClass.ZERO_PAID,
        )

    def _execute(self, request: CapabilityRequest) -> CapabilityReceipt:
        self._validate_request(request)
        status = run_git(
            self._working_root,
            ("status", "--porcelain=v1", "-z", "--untracked-files=all"),
        )
        diff = run_git(
            self._working_root,
            ("diff", "--binary", "--no-ext-diff", "--no-textconv", "--"),
        )
        numstat = run_git(
            self._working_root,
            ("diff", "--numstat", "--no-ext-diff", "--no-textconv", "--"),
        )
        if any(item.returncode != 0 for item in (status, diff, numstat)):
            raise RuntimeError("Git diff observation failed")

        changed_paths = _status_paths(status.stdout)
        numstat_binary = {
            line.split("\t", 2)[2]
            for line in numstat.stdout.splitlines()
            if line.startswith("-\t-\t")
        }
        binary_paths, uninspectable_paths, state_digest = _inspect_changed_state(
            self._working_root,
            changed_paths,
            diff.stdout,
            numstat_binary,
        )
        observed_at = self._clock.now()
        observation = Observation(
            id=f"observation-{uuid4()}",
            execution_id="",
            source=SourceRef(
                locator=f"git-diff://{self._working_root}",
                authority="GIT_DIFF",
                retrieved_at=observed_at,
            ),
            observed_at=observed_at,
            facts={
                "changed_paths": list(changed_paths),
                "binary_paths": list(binary_paths),
                "uninspectable_paths": list(uninspectable_paths),
                "diff_sha256": state_digest,
            },
            artifact_refs=(f"sha256:{state_digest}",),
        )
        return CapabilityReceipt("", False, observation)

    def _validate_request(self, request: CapabilityRequest) -> None:
        if request.operation != "git.diff":
            raise ValueError("request operation must be git.diff")
        if Path(request.target).resolve() != self._working_root:
            raise ValueError("request cannot replace the trusted Git working root")
        if request.payload:
            raise ValueError("git.diff request payload must be empty")


def _status_paths(output: str) -> tuple[str, ...]:
    paths: list[str] = []
    entries = iter(item for item in output.split("\0") if item)
    for entry in entries:
        status = entry[:2]
        path = entry[3:]
        if "R" in status or "C" in status:
            next(entries, None)
        paths.append(path)
    return tuple(sorted(paths))


def _inspect_changed_state(
    root: Path,
    changed_paths: tuple[str, ...],
    textual_diff: str,
    numstat_binary: set[str],
) -> tuple[tuple[str, ...], tuple[str, ...], str]:
    digest = hashlib.sha256(textual_diff.encode("utf-8"))
    binary = set(numstat_binary)
    uninspectable: set[str] = set()
    for relative_path in changed_paths:
        encoded_path = relative_path.encode("utf-8")
        digest.update(len(encoded_path).to_bytes(8, "big"))
        digest.update(encoded_path)
        candidate = PurePosixPath(relative_path)
        path = (root / relative_path).resolve()
        if (
            candidate.is_absolute()
            or ".." in candidate.parts
            or not path.is_relative_to(root)
            or (root / relative_path).is_symlink()
            or not path.is_file()
        ):
            uninspectable.add(relative_path)
            continue
        content = path.read_bytes()
        digest.update(len(content).to_bytes(8, "big"))
        digest.update(content)
        if b"\0" in content:
            binary.add(relative_path)
    return (
        tuple(sorted(binary)),
        tuple(sorted(uninspectable)),
        digest.hexdigest(),
    )
