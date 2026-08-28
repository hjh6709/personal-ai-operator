import json
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import PurePosixPath
from types import MappingProxyType

from pao.domain.coding import CodeChange, RepositoryFile
from pao.domain.effect import CapabilityRequest
from pao.domain.plan import WorkerProposal
from pao.domain.result import ExecutionResult, ResultCard
from pao.domain.status import ExecutionStatus, VerificationStatus


_MAX_CHANGES = 3
_MAX_REPLACEMENT_BYTES = 64 * 1024
_PROPOSAL_FIELDS = {"candidate_spec", "proposed_steps", "capability_requests"}
_REQUEST_FIELDS = {"operation", "target", "payload"}
_PAYLOAD_FIELDS = {"content", "base_sha256"}


class MalformedProposalError(ValueError):
    pass


@dataclass(frozen=True)
class ProposalEvaluation:
    changes: tuple[CodeChange, ...]
    failure: ExecutionResult | None


def parse_worker_proposal(raw_output: str) -> WorkerProposal:
    try:
        value = json.loads(raw_output)
    except (json.JSONDecodeError, TypeError) as error:
        raise MalformedProposalError("worker output is not one JSON value") from error
    if not isinstance(value, dict) or set(value) != _PROPOSAL_FIELDS:
        raise MalformedProposalError("proposal fields do not match the fixed schema")
    if value["candidate_spec"] is not None:
        raise MalformedProposalError("candidate spec changes are not accepted in M2")
    if value["proposed_steps"] != []:
        raise MalformedProposalError("worker-proposed plan steps are not accepted in M2")
    requests = value["capability_requests"]
    if not isinstance(requests, list) or not requests:
        raise MalformedProposalError("proposal must contain at least one write request")
    if len(requests) > _MAX_CHANGES:
        raise MalformedProposalError("proposal exceeds the change-count limit")

    parsed_requests = tuple(_parse_request(item) for item in requests)
    return WorkerProposal(
        candidate_spec=None,
        proposed_steps=(),
        capability_requests=parsed_requests,
    )


def validate_proposal(
    proposal: WorkerProposal,
    *,
    allowed_paths: tuple[str, ...],
    files: tuple[RepositoryFile, ...],
) -> tuple[CodeChange, ...]:
    if proposal.candidate_spec is not None or proposal.proposed_steps:
        raise MalformedProposalError("proposal cannot revise the spec or plan")
    if not proposal.capability_requests:
        raise MalformedProposalError("proposal contains no changes")
    if len(proposal.capability_requests) > _MAX_CHANGES:
        raise MalformedProposalError("proposal exceeds the change-count limit")

    current_files = {item.relative_path: item for item in files}
    seen: set[str] = set()
    changes: list[CodeChange] = []
    total_bytes = 0
    for request in proposal.capability_requests:
        path, content, base_sha256 = _validated_request(request)
        if path in seen:
            raise MalformedProposalError(f"duplicate proposal path: {path}")
        seen.add(path)
        if path not in allowed_paths:
            raise MalformedProposalError(f"proposal path is outside allowed scope: {path}")
        current = current_files.get(path)
        if current is None:
            raise MalformedProposalError(f"proposal path lacks current bounded context: {path}")
        if base_sha256 != current.sha256:
            raise MalformedProposalError(f"stale base digest for {path}")
        try:
            encoded = content.encode("utf-8")
        except UnicodeEncodeError as error:
            raise MalformedProposalError("replacement is not valid UTF-8") from error
        if "\x00" in content:
            raise MalformedProposalError("binary replacement content is not accepted")
        total_bytes += len(encoded)
        if total_bytes > _MAX_REPLACEMENT_BYTES:
            raise MalformedProposalError("proposal exceeds the replacement-byte limit")
        changes.append(CodeChange(path, base_sha256, content))
    return tuple(changes)


def evaluate_worker_output(
    raw_output: str,
    *,
    allowed_paths: tuple[str, ...],
    files: tuple[RepositoryFile, ...],
) -> ProposalEvaluation:
    try:
        proposal = parse_worker_proposal(raw_output)
        changes = validate_proposal(
            proposal,
            allowed_paths=allowed_paths,
            files=files,
        )
    except MalformedProposalError as error:
        return ProposalEvaluation((), _malformed_result(str(error)))
    return ProposalEvaluation(changes, None)


def _parse_request(value: object) -> CapabilityRequest:
    if not isinstance(value, dict) or set(value) != _REQUEST_FIELDS:
        raise MalformedProposalError("write request fields do not match the fixed schema")
    operation = value["operation"]
    target = value["target"]
    payload = value["payload"]
    if operation != "filesystem.write":
        raise MalformedProposalError("only filesystem.write may be proposed")
    if not isinstance(target, str):
        raise MalformedProposalError("proposal target must be text")
    if not isinstance(payload, dict) or set(payload) != _PAYLOAD_FIELDS:
        raise MalformedProposalError("write payload fields do not match the fixed schema")
    if not isinstance(payload["content"], str):
        raise MalformedProposalError("replacement content must be text")
    if not isinstance(payload["base_sha256"], str):
        raise MalformedProposalError("base digest must be text")
    return CapabilityRequest(
        operation=operation,
        target=target,
        payload=MappingProxyType(dict(payload)),
    )


def _validated_request(request: CapabilityRequest) -> tuple[str, str, str]:
    if request.operation != "filesystem.write":
        raise MalformedProposalError("only filesystem.write may be proposed")
    path = request.target
    candidate = PurePosixPath(path)
    if (
        not path
        or "\\" in path
        or candidate.is_absolute()
        or ".." in candidate.parts
        or candidate.as_posix() != path
    ):
        raise MalformedProposalError(f"proposal target is not a normalized relative path: {path}")
    payload: Mapping[str, object] = request.payload
    if set(payload) != _PAYLOAD_FIELDS:
        raise MalformedProposalError("write payload fields do not match the fixed schema")
    content = payload.get("content")
    base_sha256 = payload.get("base_sha256")
    if not isinstance(content, str) or not isinstance(base_sha256, str):
        raise MalformedProposalError("write payload values must be text")
    if len(base_sha256) != 64 or any(
        character not in "0123456789abcdef" for character in base_sha256
    ):
        raise MalformedProposalError("base digest must be lowercase SHA-256")
    return path, content, base_sha256


def _malformed_result(reason: str) -> ExecutionResult:
    return ExecutionResult(
        execution_status=ExecutionStatus.FAILED,
        verification_status=VerificationStatus.UNVERIFIED,
        result_card=ResultCard(
            result="Could not accept worker proposal",
            reason=f"Malformed proposal: {reason}.",
            verification=VerificationStatus.UNVERIFIED.value,
            impact="No proposed change was applied and no outcome is established.",
            next_action="Request a new structurally valid proposal.",
        ),
        evidence_refs=(),
    )
