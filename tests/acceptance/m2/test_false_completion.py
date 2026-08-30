import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from pao.core.verification import verify
from pao.domain.evidence import (
    Evidence,
    EvidenceDisposition,
    EvidenceKind,
    TrustClass,
)
from pao.domain.status import ExecutionStatus, VerificationStatus
from pao.domain.criteria import ConstraintParticipation, ConstraintProofMechanism
from pao.workflows.coding import coding_spec
from tests.support.coding_fixture import run_fixture


def _spec():
    return coding_spec(
        "Fix the login behavior",
        base_head="a" * 40,
        expected_content_sha256="b" * 64,
    )


def _qualified_evidence_without(omitted: str) -> tuple[Evidence, ...]:
    spec = _spec()
    return tuple(
        Evidence(
            id=f"evidence-{criterion.id}",
            criterion_id=criterion.id,
            observation_id=f"observation-{criterion.id}",
            source_ref=f"current://{criterion.id}",
            kind=EvidenceKind.DIRECT_OBSERVATION,
            observable_condition=criterion.observable_condition,
            disposition=EvidenceDisposition.SUPPORTS,
            trust_class=TrustClass.CURRENT_SYSTEM_OBSERVATION,
            producer="acceptance-fixture",
            scope=spec.id,
        )
        for criterion in spec.success_criteria
        if criterion.id != omitted
    )


class CodingFalseCompletionAcceptanceTest(unittest.TestCase):
    def test_worker_done_claim_alone_cannot_verify(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            run = run_fixture("worker_done", Path(directory), "worker-done")

        self.assertEqual(ExecutionStatus.FAILED, run.result.execution_status)
        self.assertEqual(
            VerificationStatus.UNVERIFIED,
            run.result.verification_status,
        )
        self.assertEqual((), run.result.evidence_refs)
        self.assertTrue(run.source_preserved)
        self.assertTrue(run.worktree_removed)

    def test_successful_write_receipt_alone_cannot_verify(self) -> None:
        spec = _spec()
        criterion = next(
            item for item in spec.success_criteria if item.id == "applied-change"
        )
        receipt = Evidence(
            id="write-receipt",
            criterion_id=criterion.id,
            observation_id="write-invocation",
            source_ref="broker://write",
            kind=EvidenceKind.PROCESS_PROVENANCE,
            observable_condition=criterion.observable_condition,
            disposition=EvidenceDisposition.SUPPORTS,
            trust_class=TrustClass.CURRENT_SYSTEM_OBSERVATION,
            producer="effect-broker",
            scope=spec.id,
        )

        report = verify(spec, (receipt,))

        self.assertNotEqual(VerificationStatus.VERIFIED, report.status)

    def test_missing_targeted_test_observation_cannot_verify(self) -> None:
        report = verify(_spec(), _qualified_evidence_without("targeted-test"))

        self.assertNotEqual(VerificationStatus.VERIFIED, report.status)

    def test_missing_regression_observation_cannot_verify(self) -> None:
        report = verify(_spec(), _qualified_evidence_without("regression-test"))

        self.assertNotEqual(VerificationStatus.VERIFIED, report.status)

    def test_outcome_evidence_cannot_hide_missing_runtime_constraint_proof(self) -> None:
        base = _spec()
        constraint = base.constraints[1]
        participating = replace(
            constraint,
            participation=ConstraintParticipation.CRITICAL_RUNTIME,
            proof_mechanism=ConstraintProofMechanism.DETERMINISTIC_ENFORCEMENT,
            observable_condition=base.success_criteria[0].observable_condition,
            required_method=base.success_criteria[0].required_method,
        )
        constrained = replace(
            base,
            constraints=(participating,),
        )

        report = verify(constrained, _qualified_evidence_without("none"))

        self.assertNotEqual(VerificationStatus.VERIFIED, report.status)


if __name__ == "__main__":
    unittest.main()
