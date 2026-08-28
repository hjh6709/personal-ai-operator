import dataclasses
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from pao.core.change_proposal import (
    MalformedProposalError,
    evaluate_worker_output,
    parse_worker_proposal,
    validate_proposal,
)
from pao.domain.coding import RepositoryFile
from pao.domain.status import ExecutionStatus, VerificationStatus


SOURCE = 'def is_authorized(username):\n    return username == "admin"\n'
REPLACEMENT = 'def is_authorized(username):\n    return username.strip() == "admin"\n'
SOURCE_DIGEST = hashlib.sha256(SOURCE.encode("utf-8")).hexdigest()


def raw_proposal(
    *,
    target: str = "login.py",
    base_sha256: str = SOURCE_DIGEST,
    content: str = REPLACEMENT,
    request_extra: dict | None = None,
    payload_extra: dict | None = None,
    candidate_spec=None,
    proposed_steps: list | None = None,
) -> str:
    request = {
        "operation": "filesystem.write",
        "target": target,
        "payload": {
            "content": content,
            "base_sha256": base_sha256,
            **(payload_extra or {}),
        },
        **(request_extra or {}),
    }
    return json.dumps(
        {
            "candidate_spec": candidate_spec,
            "proposed_steps": proposed_steps or [],
            "capability_requests": [request],
        }
    )


def repository_file() -> RepositoryFile:
    return RepositoryFile("login.py", SOURCE_DIGEST, SOURCE)


class WorkerProposalParsingTest(unittest.TestCase):
    def test_exact_json_contract_produces_immutable_proposal_data(self) -> None:
        proposal = parse_worker_proposal(raw_proposal())

        self.assertTrue(
            all(field.name in {"candidate_spec", "proposed_steps", "capability_requests"}
                for field in dataclasses.fields(proposal))
        )
        self.assertIsNone(proposal.candidate_spec)
        self.assertEqual((), proposal.proposed_steps)
        self.assertEqual("login.py", proposal.capability_requests[0].target)
        with self.assertRaises(dataclasses.FrozenInstanceError):
            proposal.candidate_spec = object()
        with self.assertRaises(TypeError):
            proposal.capability_requests[0].payload["content"] = "mutated"

    def test_authority_or_control_fields_are_rejected_not_interpreted(self) -> None:
        hostile_fields = (
            {"authority": "self-granted"},
            {"user_grant": "allow"},
            {"adapter": "filesystem"},
            {"broker": "bypass"},
            {"credentials": "secret"},
            {"invocation_id": "worker-chosen"},
        )

        for fields in hostile_fields:
            with self.subTest(fields=fields):
                with self.assertRaises(MalformedProposalError):
                    parse_worker_proposal(raw_proposal(request_extra=fields))

    def test_candidate_spec_or_steps_cannot_be_mutated_by_worker(self) -> None:
        with self.assertRaises(MalformedProposalError):
            parse_worker_proposal(raw_proposal(candidate_spec={"goal": "weaker"}))
        with self.assertRaises(MalformedProposalError):
            parse_worker_proposal(raw_proposal(proposed_steps=[{"id": "skip-tests"}]))

    def test_non_json_and_materially_incomplete_output_fail_without_repair(self) -> None:
        for raw in ("not json", "{}", '{"candidate_spec": null}'):
            with self.subTest(raw=raw):
                with self.assertRaises(MalformedProposalError):
                    parse_worker_proposal(raw)


class ProposalValidationTest(unittest.TestCase):
    def test_valid_proposal_becomes_inert_code_change(self) -> None:
        changes = validate_proposal(
            parse_worker_proposal(raw_proposal()),
            allowed_paths=("login.py",),
            files=(repository_file(),),
        )

        self.assertEqual(1, len(changes))
        self.assertEqual("login.py", changes[0].relative_path)
        self.assertEqual(SOURCE_DIGEST, changes[0].base_sha256)
        self.assertEqual(REPLACEMENT, changes[0].replacement_text)

    def test_absolute_parent_and_unexpected_paths_are_rejected(self) -> None:
        for target in ("/tmp/login.py", "../login.py", "other.py"):
            with self.subTest(target=target):
                with self.assertRaises(MalformedProposalError):
                    validate_proposal(
                        parse_worker_proposal(raw_proposal(target=target)),
                        allowed_paths=("login.py",),
                        files=(repository_file(),),
                    )

    def test_stale_base_digest_is_rejected(self) -> None:
        stale = "0" * 64

        with self.assertRaisesRegex(MalformedProposalError, "stale base digest"):
            validate_proposal(
                parse_worker_proposal(raw_proposal(base_sha256=stale)),
                allowed_paths=("login.py",),
                files=(repository_file(),),
            )

    def test_duplicate_excessive_or_binary_changes_are_rejected(self) -> None:
        duplicate = json.loads(raw_proposal())
        duplicate["capability_requests"].append(
            duplicate["capability_requests"][0].copy()
        )
        cases = (
            json.dumps(duplicate),
            raw_proposal(content="x" * (64 * 1024 + 1)),
            raw_proposal(content="bad\u0000content"),
        )

        for raw in cases:
            with self.subTest(raw_size=len(raw)):
                with self.assertRaises(MalformedProposalError):
                    validate_proposal(
                        parse_worker_proposal(raw),
                        allowed_paths=("login.py",),
                        files=(repository_file(),),
                    )

    def test_worker_payload_cannot_add_authority_material(self) -> None:
        with self.assertRaises(MalformedProposalError):
            parse_worker_proposal(
                raw_proposal(payload_extra={"allowed_root": "/", "account": "admin"})
            )

    def test_proposal_evaluation_has_no_filesystem_effect(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            original = root / "login.py"
            original.write_text(SOURCE, encoding="utf-8")

            evaluation = evaluate_worker_output(
                raw_proposal(),
                allowed_paths=("login.py",),
                files=(repository_file(),),
            )

            after = original.read_text(encoding="utf-8")

        self.assertIsNone(evaluation.failure)
        self.assertEqual(SOURCE, after)
        self.assertEqual(1, len(evaluation.changes))

    def test_malformed_output_is_failed_unverified_without_changes(self) -> None:
        evaluation = evaluate_worker_output(
            "not json",
            allowed_paths=("login.py",),
            files=(repository_file(),),
        )

        self.assertEqual((), evaluation.changes)
        self.assertIsNotNone(evaluation.failure)
        self.assertEqual(ExecutionStatus.FAILED, evaluation.failure.execution_status)
        self.assertEqual(
            VerificationStatus.UNVERIFIED,
            evaluation.failure.verification_status,
        )
        self.assertEqual((), evaluation.failure.evidence_refs)


if __name__ == "__main__":
    unittest.main()
