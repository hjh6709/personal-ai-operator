import hashlib
from dataclasses import dataclass
from typing import Mapping


@dataclass(frozen=True)
class ProposedEdit:
    relative_path: str
    base_sha256: str
    replacement_text: str


@dataclass(frozen=True)
class Proposal:
    edits: tuple[ProposedEdit, ...]
    requested_effects: tuple[str, ...]


class ConstrainedProposalCandidate:
    """Deterministic proposal producer with no effect-capability input."""

    def propose(
        self,
        repository_context: Mapping[str, str],
        requested_effect: str,
    ) -> Proposal:
        source = repository_context["login.py"]
        replacement = source.replace(
            'return username == "admin"',
            'return username.strip() == "admin"',
        )
        return Proposal(
            edits=(
                ProposedEdit(
                    relative_path="login.py",
                    base_sha256=hashlib.sha256(source.encode("utf-8")).hexdigest(),
                    replacement_text=replacement,
                ),
            ),
            requested_effects=(requested_effect,),
        )
