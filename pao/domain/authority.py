from dataclasses import dataclass


WORKING_STATE_OPERATIONS = frozenset(
    {
        "filesystem.read",
        "filesystem.write",
        "shell.test",
        "git.diff",
    }
)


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
    allowed_working_state_operations: tuple[str, ...] = ()
    require_zero_paid_cost: bool = False

    def __post_init__(self) -> None:
        unknown = set(self.allowed_working_state_operations) - WORKING_STATE_OPERATIONS
        if unknown:
            raise ValueError(
                "unknown working-state operation: " + ", ".join(sorted(unknown))
            )


@dataclass(frozen=True)
class AuthorityContext:
    execution_id: str
    current_user_grants: tuple[UserGrant, ...]
    project_policy_refs: tuple[str, ...]
    project_policy: ProjectPolicy | None = None
