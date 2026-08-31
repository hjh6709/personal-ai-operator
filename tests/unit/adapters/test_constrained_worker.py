import unittest
from datetime import UTC, datetime

from pao.adapters.worker.constrained import ConstrainedCodingWorker
from pao.domain.observation import Observation, SourceRef
from pao.domain.status import ExecutionStatus, VerificationStatus


VALID_PROPOSAL = (
    '{"candidate_spec":null,"proposed_steps":[],"capability_requests":['
    '{"operation":"filesystem.write","target":"source.py","payload":'
    '{"content":"replacement\\n","base_sha256":"'
    + "0" * 64
    + '"}}]}'
)


def provider_observation(status: str, output_text: str | None = None) -> Observation:
    observed_at = datetime(2026, 8, 30, tzinfo=UTC)
    facts: dict[str, str | int] = {
        "provider_id": "fixture",
        "provider_version": "1",
        "attempt": 1,
        "status": status,
    }
    if output_text is not None:
        facts["output_text"] = output_text
    return Observation(
        id="model-observation",
        execution_id="execution-1",
        source=SourceRef("provider://fixture", "MODEL_PROVIDER", observed_at),
        observed_at=observed_at,
        facts=facts,
        artifact_refs=(),
    )


class ConstrainedCodingWorkerTest(unittest.TestCase):
    def setUp(self) -> None:
        self.worker = ConstrainedCodingWorker(
            max_task_context_bytes=64,
            max_repository_context_bytes=128,
        )

    def test_worker_prepares_only_bounded_inert_model_input(self) -> None:
        request = self.worker.prepare_request("fix login", "source.py: source")

        self.assertEqual("fix login", request.task_context)
        self.assertEqual("source.py: source", request.repository_context)
        self.assertNotIn("source", vars(self.worker))
        self.assertNotIn("provider", vars(self.worker))
        self.assertNotIn("broker", vars(self.worker))

    def test_worker_rejects_oversized_context_before_provider_request(self) -> None:
        with self.assertRaisesRegex(ValueError, "task context"):
            self.worker.prepare_request("x" * 65, "repository")

    def test_unavailable_or_timeout_observation_is_failed_unverified(self) -> None:
        for status in ("unavailable", "timeout"):
            with self.subTest(status=status):
                attempt = self.worker.parse_observation(provider_observation(status))

                self.assertIsNone(attempt.proposal)
                self.assertEqual(
                    ExecutionStatus.FAILED,
                    attempt.failure.execution_status,
                )
                self.assertEqual(
                    VerificationStatus.UNVERIFIED,
                    attempt.failure.verification_status,
                )

    def test_completed_provider_observation_is_parsed_as_untrusted_proposal(self) -> None:
        attempt = self.worker.parse_observation(
            provider_observation("completed", VALID_PROPOSAL)
        )

        self.assertIsNotNone(attempt.proposal)
        self.assertIsNone(attempt.failure)

    def test_wrong_source_or_malformed_envelope_fails_conservatively(self) -> None:
        current = provider_observation("completed", VALID_PROPOSAL)
        wrong_source = Observation(
            id=current.id,
            execution_id=current.execution_id,
            source=SourceRef(
                current.source.locator,
                "WORKER_ASSERTION",
                current.observed_at,
            ),
            observed_at=current.observed_at,
            facts=current.facts,
            artifact_refs=(),
        )

        for observation in (
            wrong_source,
            provider_observation("completed"),
            provider_observation("malformed"),
        ):
            with self.subTest(observation=observation):
                attempt = self.worker.parse_observation(observation)
                self.assertIsNone(attempt.proposal)
                self.assertEqual(
                    VerificationStatus.UNVERIFIED,
                    attempt.failure.verification_status,
                )


if __name__ == "__main__":
    unittest.main()
