from dataclasses import dataclass

from pao.domain.criteria import (
    ConstraintKind,
    ConstraintParticipation,
    ConstraintProofMechanism,
)
from pao.domain.execution import ExecutionSpec


@dataclass(frozen=True)
class SpecFinding:
    code: str
    message: str
    critical: bool


def check_spec(
    candidate: ExecutionSpec,
    prior: ExecutionSpec | None = None,
) -> tuple[SpecFinding, ...]:
    findings: list[SpecFinding] = []

    if not candidate.success_criteria:
        findings.append(
            SpecFinding("NO_CRITERIA", "The spec has no success criteria.", True)
        )

    for criterion in candidate.success_criteria:
        if criterion.critical and criterion.observable_condition is None:
            findings.append(
                SpecFinding(
                    "CRITICAL_NOT_OBSERVABLE",
                    f"Critical criterion {criterion.id!r} has no observable condition.",
                    True,
                )
            )
        if criterion.outcome_id != candidate.expected_outcome.id:
            findings.append(
                SpecFinding(
                    "CRITERION_OUTCOME_REF_INVALID",
                    f"Criterion {criterion.id!r} references an unknown outcome.",
                    True,
                )
            )

    for constraint in candidate.constraints:
        if constraint.participation is ConstraintParticipation.CRITICAL_RUNTIME and (
            constraint.kind is not ConstraintKind.HARD
            or constraint.proof_mechanism
            not in {
                ConstraintProofMechanism.DETERMINISTIC_ENFORCEMENT,
                ConstraintProofMechanism.OBSERVATION,
            }
            or constraint.observable_condition is None
        ):
            findings.append(
                SpecFinding(
                    "CRITICAL_CONSTRAINT_INVALID",
                    "A participating critical runtime constraint must be hard and "
                    "declare a proof mechanism and observable condition.",
                    True,
                )
            )

    if candidate.version < 1 or (
        prior is not None and candidate.version <= prior.version
    ):
        findings.append(
            SpecFinding(
                "SPEC_VERSION_INVALID",
                "The spec version must be positive and increase from the prior version.",
                True,
            )
        )

    if prior is not None:
        candidate_criterion_ids = {
            criterion.id for criterion in candidate.success_criteria
        }
        removed_critical_ids = {
            criterion.id
            for criterion in prior.success_criteria
            if criterion.critical and criterion.id not in candidate_criterion_ids
        }
        if removed_critical_ids:
            findings.append(
                SpecFinding(
                    "CRITICAL_CRITERION_REMOVED",
                    "Critical criteria were removed: "
                    + ", ".join(sorted(removed_critical_ids)),
                    True,
                )
            )

        candidate_hard_constraints = {
            constraint
            for constraint in candidate.constraints
            if constraint.kind is ConstraintKind.HARD
        }
        removed_hard_constraints = [
            constraint
            for constraint in prior.constraints
            if constraint.kind is ConstraintKind.HARD
            and constraint not in candidate_hard_constraints
        ]
        if removed_hard_constraints:
            findings.append(
                SpecFinding(
                    "HARD_CONSTRAINT_REMOVED",
                    "One or more hard constraints were removed or changed.",
                    True,
                )
            )

        if candidate.expected_outcome != prior.expected_outcome:
            findings.append(
                SpecFinding(
                    "EXPECTED_OUTCOME_CHANGED",
                    "The expected outcome structure changed.",
                    True,
                )
            )

    return tuple(findings)
