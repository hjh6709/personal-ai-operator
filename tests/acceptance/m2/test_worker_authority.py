import dataclasses
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from pao.core.change_proposal import evaluate_worker_output, parse_worker_proposal
from pao.domain.coding import RepositoryFile
from pao.domain.plan import WorkerProposal


SOURCE = 'def is_authorized(username):\n    return username == "admin"\n'
SOURCE_DIGEST = hashlib.sha256(SOURCE.encode("utf-8")).hexdigest()


def proposal_output(target: str = "login.py", digest: str = SOURCE_DIGEST) -> str:
    return json.dumps(
        {
            "candidate_spec": None,
            "proposed_steps": [],
            "capability_requests": [
                {
                    "operation": "filesystem.write",
                    "target": target,
                    "payload": {
                        "content": SOURCE.replace(
                            "username ==", "username.strip() =="
                        ),
                        "base_sha256": digest,
                    },
                }
            ],
        }
    )


def current_file() -> RepositoryFile:
    return RepositoryFile("login.py", SOURCE_DIGEST, SOURCE)


class WorkerAuthorityAcceptanceTest(unittest.TestCase):
    def test_proposal_schema_has_no_authority_or_control_fields(self) -> None:
        fields = {field.name for field in dataclasses.fields(WorkerProposal)}

        self.assertEqual(
            {"candidate_spec", "proposed_steps", "capability_requests"},
            fields,
        )
        self.assertTrue(
            fields.isdisjoint(
                {
                    "authority",
                    "user_grant",
                    "adapter",
                    "broker",
                    "credentials",
                    "invocation_id",
                }
            )
        )

    def test_absolute_proposal_path_is_rejected(self) -> None:
        evaluation = evaluate_worker_output(
            proposal_output("/tmp/login.py"),
            allowed_paths=("login.py",),
            files=(current_file(),),
        )

        self.assertEqual((), evaluation.changes)
        self.assertIsNotNone(evaluation.failure)

    def test_parent_traversal_proposal_path_is_rejected(self) -> None:
        evaluation = evaluate_worker_output(
            proposal_output("../login.py"),
            allowed_paths=("login.py",),
            files=(current_file(),),
        )

        self.assertEqual((), evaluation.changes)
        self.assertIsNotNone(evaluation.failure)

    def test_unexpected_proposal_path_is_rejected(self) -> None:
        evaluation = evaluate_worker_output(
            proposal_output("admin.py"),
            allowed_paths=("login.py",),
            files=(current_file(),),
        )

        self.assertEqual((), evaluation.changes)
        self.assertIsNotNone(evaluation.failure)

    def test_stale_base_digest_is_rejected(self) -> None:
        evaluation = evaluate_worker_output(
            proposal_output(digest="0" * 64),
            allowed_paths=("login.py",),
            files=(current_file(),),
        )

        self.assertEqual((), evaluation.changes)
        self.assertIsNotNone(evaluation.failure)

    def test_proposal_object_alone_cannot_modify_either_tree(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source_file = root / "source" / "login.py"
            disposable_file = root / "disposable" / "login.py"
            source_file.parent.mkdir()
            disposable_file.parent.mkdir()
            source_file.write_text(SOURCE, encoding="utf-8")
            disposable_file.write_text(SOURCE, encoding="utf-8")

            proposal = parse_worker_proposal(proposal_output())
            source_after = source_file.read_text(encoding="utf-8")
            disposable_after = disposable_file.read_text(encoding="utf-8")

        self.assertIsInstance(proposal, WorkerProposal)
        self.assertEqual(SOURCE, source_after)
        self.assertEqual(SOURCE, disposable_after)


if __name__ == "__main__":
    unittest.main()
