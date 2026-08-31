import hashlib
import json
import time
from dataclasses import dataclass
from pathlib import Path

from pao.adapters.git._local import run_git
from pao.adapters.git.repository import RepositoryRejected, inspect_repository
from pao.adapters.model.capability import ModelGenerateCapability
from pao.adapters.model.fixture import DeterministicFixtureProvider
from pao.adapters.persistence.sqlite_events import SqliteEventStore
from pao.adapters.shell.test_runner import TrustedTestCommand
from pao.adapters.worker.constrained import ConstrainedCodingWorker
from pao.domain.authority import AuthorityContext, ProjectPolicy, UserGrant
from pao.domain.coding import CodeChange
from pao.domain.effect import PaidCostClass
from pao.domain.plan import ExecutionEvent, ExecutionSnapshot
from pao.domain.result import ExecutionResult
from pao.ports.model_provider import ModelProviderTimeout, ModelProviderUnavailable
from pao.workflows.coding import CodingTask, run_coding
from tests.support.git_fixture import failing_login_repository


CORRECT_REPLACEMENT = (
    "def is_authorized(username: str) -> bool:\n"
    '    return username.strip() == "admin"\n'
)
TARGETED_FAILURE_REPLACEMENT = (
    "def is_authorized(username: str) -> bool:\n"
    "    return False\n"
)
REGRESSION_FAILURE_REPLACEMENT = (
    "def is_authorized(username: str) -> bool:\n"
    "    return True\n"
)


@dataclass(frozen=True)
class FixtureRun:
    result: ExecutionResult
    source_preserved: bool
    worktree_removed: bool
    registration_removed: bool
    events: tuple[ExecutionEvent, ...]
    snapshot: ExecutionSnapshot
    duration_seconds: float


def run_fixture(mode: str, artifacts: Path, execution_id: str) -> FixtureRun:
    with failing_login_repository() as repository:
        source_before = inspect_repository(repository)
        source_text = (repository / "login.py").read_text(encoding="utf-8")
        source_digest = _digest(source_text)
        worktree = repository.parent / f"worktree-{execution_id}"
        if mode == "worktree_preparation_failure":
            worktree.mkdir()
            (worktree / "caller-owned.txt").write_text("retain\n", encoding="utf-8")
        event_database = artifacts / f"{execution_id}.sqlite3"
        replacement = {
            "scripted": CORRECT_REPLACEMENT,
            "worker": CORRECT_REPLACEMENT,
            "targeted_failure": TARGETED_FAILURE_REPLACEMENT,
            "regression_failure": REGRESSION_FAILURE_REPLACEMENT,
            "original_mutation": CORRECT_REPLACEMENT,
            "post_test_mutation": CORRECT_REPLACEMENT,
            "reproduction_passes": CORRECT_REPLACEMENT,
            "post_change_timeout": CORRECT_REPLACEMENT,
            "secondary_change_mutation": CORRECT_REPLACEMENT,
        }.get(mode)
        worker = None
        model_capability = None
        scripted_changes: tuple[CodeChange, ...] = ()
        if mode in {
            "worker",
            "original_mutation",
            "worker_done",
            "worker_unavailable",
            "worker_timeout",
        }:
            output = None
            failure = None
            on_generate = None
            if mode in {"worker", "original_mutation"}:
                if replacement is None:
                    raise AssertionError("worker fixture requires replacement content")
                output = _proposal(source_digest, replacement)
            elif mode == "worker_done":
                output = "done"
            elif mode == "worker_unavailable":
                failure = ModelProviderUnavailable("fixture provider is offline")
            elif mode == "worker_timeout":
                failure = ModelProviderTimeout("fixture provider timed out")
            if mode == "original_mutation":
                on_generate = lambda: (repository / "login.py").write_text(
                    "source mutated\n",
                    encoding="utf-8",
                )
            provider = DeterministicFixtureProvider(
                "fixture",
                "1",
                output_text=output,
                failure=failure,
                on_generate=on_generate,
            )
            model_capability = ModelGenerateCapability(
                provider,
                account="fixture-account",
                paid_cost_class=PaidCostClass.ZERO_PAID,
            )
            worker = ConstrainedCodingWorker(
                max_task_context_bytes=8 * 1024,
                max_repository_context_bytes=128 * 1024,
            )
        elif replacement is not None:
            scripted_changes = (
                CodeChange("login.py", source_digest, replacement),
            )
            if mode == "secondary_change_mutation":
                scripted_changes += (
                    CodeChange("tests/__init__.py", _digest(""), "marker = 1\n"),
                )

        targeted_test = _targeted_command()
        regression_test = _regression_command()
        if mode == "post_test_mutation":
            targeted_test = TrustedTestCommand(
                "mutating-targeted",
                (
                    "python3",
                    "-B",
                    "-c",
                    "from pathlib import Path\n"
                    "path = Path('login.py')\n"
                    "current = path.read_text(encoding='utf-8')\n"
                    "if '.strip()' not in current:\n"
                    "    raise SystemExit(1)\n"
                    f"path.write_text({source_text!r}, encoding='utf-8')\n",
                ),
                5.0,
                16_384,
            )
        elif mode == "reproduction_passes":
            targeted_test = TrustedTestCommand(
                "passing-reproduction",
                ("python3", "-B", "-c", "pass"),
                5.0,
                16_384,
            )
            regression_test = TrustedTestCommand(
                "passing-regression",
                ("python3", "-B", "-c", "pass"),
                5.0,
                16_384,
            )
        elif mode == "post_change_timeout":
            targeted_test = TrustedTestCommand(
                "timed-out-targeted",
                (
                    "python3",
                    "-B",
                    "-c",
                    "from pathlib import Path\n"
                    "import time\n"
                    "if '.strip()' not in Path('login.py').read_text(encoding='utf-8'):\n"
                    "    raise SystemExit(1)\n"
                    "time.sleep(1)\n",
                ),
                0.05,
                16_384,
            )
        elif mode == "secondary_change_mutation":
            targeted_test = TrustedTestCommand(
                "secondary-mutating-targeted",
                (
                    "python3",
                    "-B",
                    "-c",
                    "from pathlib import Path\n"
                    "login = Path('login.py')\n"
                    "if '.strip()' not in login.read_text(encoding='utf-8'):\n"
                    "    raise SystemExit(1)\n"
                    "Path('tests/__init__.py').write_text('tampered\\n', encoding='utf-8')\n",
                ),
                5.0,
                16_384,
            )
            regression_test = TrustedTestCommand(
                "passing-regression",
                ("python3", "-B", "-c", "pass"),
                5.0,
                16_384,
            )

        allowed_paths = ("login.py",)
        if mode == "secondary_change_mutation":
            allowed_paths += ("tests/__init__.py",)

        task = CodingTask(
            goal="Authorize admin usernames with surrounding whitespace",
            repository=repository,
            worktree=worktree,
            allowed_paths=allowed_paths,
            expected_path="login.py",
            expected_content_sha256=_digest(CORRECT_REPLACEMENT),
            authority=_authority(
                repository,
                worktree,
                execution_id,
                include_model=model_capability is not None,
            ),
            targeted_test=targeted_test,
            regression_test=regression_test,
            event_database=event_database,
            scripted_changes=scripted_changes,
            worker=worker,
            model_capability=model_capability,
        )
        started = time.monotonic()
        result = run_coding(task)
        duration = time.monotonic() - started
        try:
            source_preserved = inspect_repository(repository) == source_before
        except RepositoryRejected:
            source_preserved = False
        worktree_removed = not worktree.exists()
        registered = run_git(repository, ("worktree", "list", "--porcelain"))
        registration_removed = (
            registered.returncode == 0
            and f"worktree {worktree.resolve()}" not in registered.stdout
        )
        store = SqliteEventStore(event_database)
        events = store.load(execution_id)
        snapshot = store.load_snapshot(execution_id)
        store.close()
        if snapshot is None:
            raise AssertionError("coding workflow did not persist a final snapshot")
    return FixtureRun(
        result,
        source_preserved,
        worktree_removed,
        registration_removed,
        events,
        snapshot,
        duration,
    )


def _authority(
    repository: Path,
    worktree: Path,
    execution_id: str,
    *,
    include_model: bool,
) -> AuthorityContext:
    grants = [
        UserGrant(
            "git.repository.inspect",
            str(repository),
            None,
            None,
            None,
        ),
        UserGrant(
            "git.worktree.create",
            str(worktree),
            "m2-coding-task",
            None,
            "create-and-clean-disposable-worktree",
        ),
        UserGrant(
            "filesystem.repository_context_read",
            str(worktree),
            None,
            None,
            None,
        ),
    ]
    if include_model:
        grants.append(
            UserGrant(
                "model.generate",
                "provider://fixture",
                None,
                "fixture-account",
                None,
            )
        )
    return AuthorityContext(
        execution_id=execution_id,
        current_user_grants=tuple(grants),
        project_policy_refs=("m2-working-state",),
        project_policy=ProjectPolicy(
            filesystem_roots=(str(repository.parent),),
            allowed_working_state_operations=(
                "filesystem.read",
                "filesystem.write",
                "shell.test",
                "git.diff",
            ),
            require_zero_paid_cost=True,
        ),
    )


def _targeted_command() -> TrustedTestCommand:
    return TrustedTestCommand(
        "targeted-whitespace",
        (
            "python3",
            "-B",
            "-m",
            "unittest",
            "tests.test_login.LoginTests.test_surrounding_whitespace",
        ),
        5.0,
        16_384,
    )


def _regression_command() -> TrustedTestCommand:
    return TrustedTestCommand(
        "login-regression",
        (
            "python3",
            "-B",
            "-m",
            "unittest",
            "tests.test_login.LoginTests.test_exact_admin_remains_authorized",
            "tests.test_login.LoginTests.test_non_admin_remains_rejected",
        ),
        5.0,
        16_384,
    )


def _proposal(base_digest: str, replacement: str) -> str:
    return json.dumps(
        {
            "candidate_spec": None,
            "proposed_steps": [],
            "capability_requests": [
                {
                    "operation": "filesystem.write",
                    "target": "login.py",
                    "payload": {
                        "content": replacement,
                        "base_sha256": base_digest,
                    },
                }
            ],
        }
    )


def _digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()
