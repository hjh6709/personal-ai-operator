from dataclasses import dataclass


@dataclass(frozen=True)
class UserGrant:
    operation: str
    target: str
    payload_digest: str | None
    account: str | None
    consequences_digest: str | None


@dataclass(frozen=True)
class AuthorityContext:
    execution_id: str
    current_user_grants: tuple[UserGrant, ...]
    project_policy_refs: tuple[str, ...]
