from dataclasses import dataclass


@dataclass(frozen=True)
class UserGrant:
    operation: str
    target: str
    payload_digest: str | None
    account: str | None
    consequences_digest: str | None


@dataclass(frozen=True)
class ProjectPolicy:
    denied_operations: tuple[str, ...] = ()
    filesystem_roots: tuple[str, ...] = ()
    max_resource_units: float | None = None
    deny_sensitive_data: bool = False


@dataclass(frozen=True)
class AuthorityContext:
    execution_id: str
    current_user_grants: tuple[UserGrant, ...]
    project_policy_refs: tuple[str, ...]
    project_policy: ProjectPolicy | None = None
