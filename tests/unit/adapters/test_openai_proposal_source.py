import ast
import hashlib
import json
import unittest
from pathlib import Path

from pao.adapters.model.openai_responses import (
    OpenAIProposalConfig,
    OpenAIProposalSource,
)
from pao.adapters.worker.constrained import ProposalSourceTimeout, ProposalSourceUnavailable
from pao.core.change_proposal import (
    MalformedProposalError,
    parse_worker_proposal,
    validate_proposal,
)
from pao.domain.coding import RepositoryFile


SOURCE = 'def is_authorized(username):\n    return username == "admin"\n'
DIGEST = hashlib.sha256(SOURCE.encode("utf-8")).hexdigest()
VALID_PROPOSAL = json.dumps(
    {
        "candidate_spec": None,
        "proposed_steps": [],
        "capability_requests": [
            {
                "operation": "filesystem.write",
                "target": "login.py",
                "payload": {
                    "content": SOURCE.replace("username ==", "username.strip() =="),
                    "base_sha256": DIGEST,
                },
            }
        ],
    }
)


class RecordingTransport:
    def __init__(self, output_text: str = VALID_PROPOSAL) -> None:
        self.output_text = output_text
        self.calls: list[dict] = []
        self.error: Exception | None = None
        self.raw_response: bytes | None = None

    def create_response(
        self,
        *,
        endpoint: str,
        authorization: str,
        body: bytes,
        timeout_seconds: float,
        max_response_bytes: int,
    ) -> bytes:
        self.calls.append(
            {
                "endpoint": endpoint,
                "authorization": authorization,
                "body": body,
                "timeout_seconds": timeout_seconds,
                "max_response_bytes": max_response_bytes,
            }
        )
        if self.error is not None:
            raise self.error
        if self.raw_response is not None:
            return self.raw_response
        return json.dumps(
            {"status": "completed", "output_text": self.output_text}
        ).encode("utf-8")


def source(
    transport: RecordingTransport,
    *,
    environment: dict[str, str] | None = None,
    max_response_bytes: int = 16_384,
) -> OpenAIProposalSource:
    return OpenAIProposalSource(
        OpenAIProposalConfig(
            model="gpt-5.4-mini",
            credential_env="OPENAI_API_KEY",
            request_timeout_seconds=2.0,
            max_response_bytes=max_response_bytes,
        ),
        transport=transport,
        environment={"OPENAI_API_KEY": "live-secret"}
        if environment is None
        else environment,
    )


class OpenAIProposalSourceTest(unittest.TestCase):
    def test_only_bounded_text_context_is_sent_to_the_model_endpoint(self) -> None:
        transport = RecordingTransport()

        raw = source(transport).generate(
            "Fix surrounding whitespace",
            f"FILE login.py SHA256 {DIGEST}\n{SOURCE}",
        )

        request = json.loads(transport.calls[0]["body"])
        self.assertEqual(VALID_PROPOSAL, raw)
        self.assertEqual("gpt-5.4-mini", request["model"])
        self.assertEqual([], request["tools"])
        self.assertFalse(request["store"])
        self.assertIn("Fix surrounding whitespace", request["input"])
        self.assertIn(SOURCE, request["input"])
        self.assertNotIn("live-secret", transport.calls[0]["body"].decode())

    def test_missing_credential_prevents_network_invocation(self) -> None:
        transport = RecordingTransport()

        with self.assertRaisesRegex(
            ProposalSourceUnavailable,
            "credential is not configured",
        ):
            source(transport, environment={}).generate("task", "repository")

        self.assertEqual([], transport.calls)

    def test_credential_exists_only_at_transport_authentication_boundary(self) -> None:
        transport = RecordingTransport()

        output = source(transport).generate("task", "repository")

        self.assertEqual("Bearer live-secret", transport.calls[0]["authorization"])
        self.assertNotIn("live-secret", transport.calls[0]["body"].decode())
        self.assertNotIn("live-secret", output)

    def test_transport_failure_does_not_expose_credential_in_error(self) -> None:
        transport = RecordingTransport()
        transport.error = OSError("server rejected Bearer live-secret")

        with self.assertRaises(ProposalSourceUnavailable) as raised:
            source(transport).generate("task", "repository")

        self.assertNotIn("live-secret", str(raised.exception))
        self.assertIsNone(raised.exception.__cause__)

    def test_provider_timeout_is_reported_without_exposing_credential(self) -> None:
        transport = RecordingTransport()
        transport.error = TimeoutError("Bearer live-secret timed out")

        with self.assertRaises(ProposalSourceTimeout) as raised:
            source(transport).generate("task", "repository")

        self.assertIn("timed out", str(raised.exception).lower())
        self.assertNotIn("live-secret", str(raised.exception))

    def test_oversized_response_is_rejected_conservatively(self) -> None:
        transport = RecordingTransport()
        transport.raw_response = b"x" * 65

        with self.assertRaisesRegex(ProposalSourceUnavailable, "response bound"):
            source(transport, max_response_bytes=64).generate("task", "repository")

    def test_incomplete_response_is_rejected_conservatively(self) -> None:
        transport = RecordingTransport()
        transport.raw_response = json.dumps(
            {"status": "incomplete", "output_text": VALID_PROPOSAL}
        ).encode("utf-8")

        with self.assertRaisesRegex(ProposalSourceUnavailable, "not completed"):
            source(transport).generate("task", "repository")

    def test_malformed_model_output_cannot_become_worker_proposal(self) -> None:
        output = source(RecordingTransport("not JSON")).generate("task", "repository")

        with self.assertRaises(MalformedProposalError):
            parse_worker_proposal(output)

    def test_authority_shaped_model_output_is_rejected_by_existing_parser(self) -> None:
        value = json.loads(VALID_PROPOSAL)
        value["authority"] = {"allowed_root": "/"}
        output = source(RecordingTransport(json.dumps(value))).generate(
            "task",
            "repository",
        )

        with self.assertRaises(MalformedProposalError):
            parse_worker_proposal(output)

    def test_outside_path_from_model_is_rejected_by_existing_validation(self) -> None:
        value = json.loads(VALID_PROPOSAL)
        value["capability_requests"][0]["target"] = "../login.py"
        output = source(RecordingTransport(json.dumps(value))).generate(
            "task",
            "repository",
        )
        proposal = parse_worker_proposal(output)

        with self.assertRaises(MalformedProposalError):
            validate_proposal(
                proposal,
                allowed_paths=("login.py",),
                files=(RepositoryFile("login.py", DIGEST, SOURCE),),
            )

    def test_adapter_imports_no_effect_or_host_access_dependency(self) -> None:
        adapter = Path(__file__).parents[3] / "pao/adapters/model/openai_responses.py"
        tree = ast.parse(adapter.read_text(encoding="utf-8"))
        imports = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imports.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module is not None:
                imports.add(node.module)

        forbidden = {
            "subprocess",
            "pathlib",
            "pao.adapters.filesystem",
            "pao.adapters.git",
            "pao.adapters.shell",
            "pao.core.effect_broker",
            "pao.domain.authority",
        }
        self.assertTrue(imports.isdisjoint(forbidden), imports & forbidden)


if __name__ == "__main__":
    unittest.main()
