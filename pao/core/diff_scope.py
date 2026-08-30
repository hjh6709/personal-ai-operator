from dataclasses import dataclass

from pao.domain.observation import Observation


@dataclass(frozen=True)
class ScopeReport:
    changed_paths: tuple[str, ...]
    unexpected_paths: tuple[str, ...]
    binary_paths: tuple[str, ...]
    uninspectable_paths: tuple[str, ...]
    within_scope: bool


def evaluate_diff_scope(
    observation: Observation,
    allowed_paths: tuple[str, ...],
) -> ScopeReport:
    changed = _text_items(observation.facts.get("changed_paths"))
    binary = _text_items(observation.facts.get("binary_paths"))
    uninspectable = _text_items(observation.facts.get("uninspectable_paths"))
    allowed = frozenset(allowed_paths)
    unexpected = tuple(path for path in changed if path not in allowed)
    trustworthy = observation.source.authority == "GIT_DIFF"
    return ScopeReport(
        changed_paths=changed,
        unexpected_paths=unexpected,
        binary_paths=binary,
        uninspectable_paths=uninspectable,
        within_scope=(
            trustworthy
            and bool(changed)
            and not unexpected
            and not binary
            and not uninspectable
        ),
    )


def _text_items(value: object) -> tuple[str, ...]:
    if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
        return ()
    return tuple(value)
