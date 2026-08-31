import json
import os
import socket
import urllib.request
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol

from pao.ports.model_provider import (
    ModelProviderTimeout as ProposalSourceTimeout,
    ModelProviderUnavailable as ProposalSourceUnavailable,
)


_RESPONSES_ENDPOINT = "https://api.openai.com/v1/responses"
_PROPOSAL_INSTRUCTIONS = """Return exactly one JSON object matching the supplied schema.
Propose complete replacement content only for files present in the repository context.
Use normalized relative target paths and copy the current base SHA-256 exactly.
Do not include shell commands, Git commands, authority fields, or explanatory text."""
_PROPOSAL_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["candidate_spec", "proposed_steps", "capability_requests"],
    "properties": {
        "candidate_spec": {"type": "null"},
        "proposed_steps": {"type": "array", "maxItems": 0},
        "capability_requests": {
            "type": "array",
            "minItems": 1,
            "maxItems": 3,
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["operation", "target", "payload"],
                "properties": {
                    "operation": {"type": "string", "enum": ["filesystem.write"]},
                    "target": {"type": "string"},
                    "payload": {
                        "type": "object",
                        "additionalProperties": False,
                        "required": ["content", "base_sha256"],
                        "properties": {
                            "content": {"type": "string"},
                            "base_sha256": {
                                "type": "string",
                                "pattern": "^[0-9a-f]{64}$",
                            },
                        },
                    },
                },
            },
        },
    },
}


@dataclass(frozen=True)
class OpenAIProposalConfig:
    model: str
    credential_env: str
    request_timeout_seconds: float
    max_response_bytes: int
    max_task_context_bytes: int = 8 * 1024
    max_repository_context_bytes: int = 128 * 1024

    def __post_init__(self) -> None:
        if not self.model:
            raise ValueError("model must not be empty")
        if not self.credential_env:
            raise ValueError("credential environment name must not be empty")
        if self.request_timeout_seconds <= 0:
            raise ValueError("request timeout must be positive")
        if self.max_response_bytes <= 0:
            raise ValueError("response bound must be positive")
        if self.max_task_context_bytes <= 0 or self.max_repository_context_bytes <= 0:
            raise ValueError("context bounds must be positive")


class _OpenAITransport(Protocol):
    def create_response(
        self,
        *,
        endpoint: str,
        authorization: str,
        body: bytes,
        timeout_seconds: float,
        max_response_bytes: int,
    ) -> bytes: ...


class _ResponseTooLarge(RuntimeError):
    pass


class _UrllibOpenAITransport:
    def create_response(
        self,
        *,
        endpoint: str,
        authorization: str,
        body: bytes,
        timeout_seconds: float,
        max_response_bytes: int,
    ) -> bytes:
        request = urllib.request.Request(
            endpoint,
            data=body,
            headers={
                "Authorization": authorization,
                "Content-Type": "application/json",
            },
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
            content = response.read(max_response_bytes + 1)
        if len(content) > max_response_bytes:
            raise _ResponseTooLarge
        return content


class OpenAIProposalSource:
    def __init__(
        self,
        config: OpenAIProposalConfig,
        *,
        transport: _OpenAITransport | None = None,
        environment: Mapping[str, str] | None = None,
    ) -> None:
        self._config = config
        self._transport = transport or _UrllibOpenAITransport()
        self._environment = os.environ if environment is None else environment

    def generate(self, task_context: str, repository_context: str) -> str:
        task = _bounded_context(
            "task",
            task_context,
            self._config.max_task_context_bytes,
        )
        repository = _bounded_context(
            "repository",
            repository_context,
            self._config.max_repository_context_bytes,
        )
        credential = self._environment.get(self._config.credential_env)
        if not credential:
            raise ProposalSourceUnavailable(
                "OpenAI proposal source credential is not configured."
            )
        body = json.dumps(
            {
                "model": self._config.model,
                "instructions": _PROPOSAL_INSTRUCTIONS,
                "input": f"TASK CONTEXT\n{task}\n\nREPOSITORY CONTEXT\n{repository}",
                "text": {
                    "format": {
                        "type": "json_schema",
                        "name": "worker_proposal",
                        "strict": True,
                        "schema": _PROPOSAL_SCHEMA,
                    }
                },
                "tools": [],
                "store": False,
                "max_output_tokens": 4096,
            },
            separators=(",", ":"),
        ).encode("utf-8")
        try:
            response = self._transport.create_response(
                endpoint=_RESPONSES_ENDPOINT,
                authorization=f"Bearer {credential}",
                body=body,
                timeout_seconds=self._config.request_timeout_seconds,
                max_response_bytes=self._config.max_response_bytes,
            )
        except (TimeoutError, socket.timeout):
            raise ProposalSourceTimeout(
                "OpenAI proposal source timed out."
            ) from None
        except _ResponseTooLarge:
            raise ProposalSourceUnavailable(
                "OpenAI proposal source exceeded its response bound."
            ) from None
        except OSError:
            raise ProposalSourceUnavailable(
                "OpenAI proposal source is unavailable."
            ) from None
        if len(response) > self._config.max_response_bytes:
            raise ProposalSourceUnavailable(
                "OpenAI proposal source exceeded its response bound."
            )
        return _extract_output_text(response)


def _bounded_context(label: str, value: str, maximum_bytes: int) -> str:
    if not isinstance(value, str):
        raise ProposalSourceUnavailable(f"OpenAI {label} context must be text.")
    if len(value.encode("utf-8")) > maximum_bytes:
        raise ProposalSourceUnavailable(
            f"OpenAI {label} context exceeds its configured bound."
        )
    return value


def _extract_output_text(response: bytes) -> str:
    try:
        document = json.loads(response)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ProposalSourceUnavailable(
            "OpenAI proposal source returned an invalid response envelope."
        ) from error
    if isinstance(document, dict) and document.get("status") not in (None, "completed"):
        raise ProposalSourceUnavailable(
            "OpenAI proposal source response was not completed."
        )
    direct = document.get("output_text") if isinstance(document, dict) else None
    if isinstance(direct, str):
        return direct
    output = document.get("output") if isinstance(document, dict) else None
    if isinstance(output, list):
        texts = [
            part["text"]
            for item in output
            if isinstance(item, dict) and item.get("type") == "message"
            for part in item.get("content", [])
            if isinstance(part, dict)
            and part.get("type") == "output_text"
            and isinstance(part.get("text"), str)
        ]
        if len(texts) == 1:
            return texts[0]
    raise ProposalSourceUnavailable(
        "OpenAI proposal source returned no single structured text output."
    )
