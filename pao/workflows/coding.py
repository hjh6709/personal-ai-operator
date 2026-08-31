import hashlib
import json
import re
import tempfile
from dataclasses import dataclass, replace
from pathlib import Path, PurePosixPath
from typing import Mapping
from uuid import uuid4

from pao.adapters.filesystem.mutate import ControlledFileWriter
from pao.adapters.filesystem.observe import FileContentCapability
from pao.adapters.filesystem.repository_read import RepositoryContextReadCapability
from pao.adapters.model.capability import ModelGenerateCapability
from pao.adapters.model.fixture import DeterministicFixtureProvider
from pao.adapters.git.diff import GitDiffCapability
from pao.adapters.git.repository import (
    GitRepositoryInspectionCapability,
    RepositoryRejected,
    RepositorySnapshot,
)
from pao.adapters.git.worktree import GitWorktreeCapability
from pao.adapters.persistence.sqlite_events import SqliteEventStore
from pao.adapters.shell.bounded_process import BoundedProcessRunner
from pao.adapters.shell.test_runner import TrustedTestCapability, TrustedTestCommand
from pao.adapters.worker.constrained import ConstrainedCodingWorker
from pao.core.change_proposal import MalformedProposalError, validate_proposal
from pao.core.condition_evaluator import (
    constraint_evidence_from_observation,
    evidence_from_observation,
)
from pao.core.diff_scope import evaluate_diff_scope
from pao.core.effect_broker import EffectBroker
from pao.core.policy import RulePolicyGate
from pao.core.result_presenter import present_result
from pao.core.spec_sanity import check_spec
from pao.core.verification import verify
from pao.domain.authority import AuthorityContext, ProjectPolicy, UserGrant
from pao.domain.coding import CodeChange, RepositoryFile
from pao.domain.criteria import (
    Constraint,
    ConstraintKind,
    ConstraintParticipation,
    ConstraintProofMechanism,
    ExpectedOutcome,
    ObservableCondition,
    SuccessCriterion,
    VerificationMethod,
)
from pao.domain.effect import (
    CapabilityRequest,
    EffectDescription,
    EffectRequest,
    PaidCostClass,
    PolicyDecision,
    PolicyOutcome,
)
from pao.domain.evidence import Evidence, VerificationReport
from pao.domain.execution import ExecutionSpec, ResourceLimits
from pao.domain.observation import Observation, SourceRef
from pao.domain.plan import ExecutionEvent, ExecutionSnapshot, WorkerProposal
from pao.domain.result import ExecutionResult, ResultCard
from pao.domain.status import ExecutionStatus, VerificationStatus
from pao.ports.clock import SystemClock


_WORKTREE_CONSEQUENCES = "create-and-clean-disposable-worktree"
_WRITE_CONSEQUENCES = "apply-validated-code-change"
_MAX_REPOSITORY_CONTEXT_BYTES = 128 * 1024
_FIXTURE_EXPECTED_PATH = "login.py"
_FIXTURE_REPLACEMENT = (
    "def is_authorized(username: str) -> bool:\n"
    '    return username.strip() == "admin"\n'
)
_FORBIDDEN_LATER_EFFECTS = frozenset(
    {
        "filesystem.promote",
        "git.commit",
        "git.push",
        "git.pull_request.create",
        "deployment.deploy",
    }
)
_DOTTED_TEST = re.compile(r"[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)+")


@dataclass(frozen=True)
class CodingTask:
    goal: str
    repository: Path
    worktree: Path
    allowed_paths: tuple[str, ...]
    expected_path: str
    expected_content_sha256: str
    authority: AuthorityContext
    targeted_test: TrustedTestCommand
    regression_test: TrustedTestCommand
    event_database: Path
    task_digest: str = "m2-coding-task"
    scripted_changes: tuple[CodeChange, ...] = ()
    worker: ConstrainedCodingWorker | None = None
    model_capability: ModelGenerateCapability | None = None


@dataclass(frozen=True)
class _WorkingOutcome:
    evidence: tuple[Evidence, ...]
    direct_result: ExecutionResult | None


class _AuditTrail:
    def __init__(self, store: SqliteEventStore, execution_id: str) -> None:
        self._store = store
        self._execution_id = execution_id
        self._sequence = 0
        self._allowed_effects: list[EffectDescription] = []
        self._policy_refs: dict[str, list[str]] = {}
        self._policy_effects: dict[str, EffectDescription] = {}
        self._cleanup_payload: Mapping | None = None
        self._readback_paths: list[str] = []

    @property
    def execution_id(self) -> str:
        return self._execution_id

    def append(self, event_type: str, payload: Mapping) -> None:
        self._sequence += 1
        self._store.append(
            ExecutionEvent(
                self._execution_id,
                self._sequence,
                event_type,
                payload,
            )
        )

    def record_policy(
        self,
        effect: EffectRequest,
        decision: PolicyDecision,
    ) -> None:
        operation = effect.description.operation
        self._policy_refs.setdefault(operation, []).append(effect.invocation_id)
        self._policy_effects[operation] = effect.description
        if decision.outcome is PolicyOutcome.ALLOW:
            self._allowed_effects.append(effect.description)

    def policy_ref(self, operation: str) -> str:
        references = self._policy_refs.get(operation, ())
        if not references:
            raise RuntimeError(f"missing policy reference for {operation}")
        return references[-1]

    def policy_refs(self, operation: str) -> tuple[str, ...]:
        return tuple(self._policy_refs.get(operation, ()))

    def effect_description(self, operation: str) -> EffectDescription:
        try:
            return self._policy_effects[operation]
        except KeyError as error:
            raise RuntimeError(f"missing effect description for {operation}") from error

    def record_cleanup(self, succeeded: bool, retained_path: str | None) -> None:
        payload = {
            "succeeded": succeeded,
            "policy_decision_ref": self.policy_ref("git.worktree.create"),
        }
        if retained_path is not None:
            payload["retained_path"] = retained_path
        self._cleanup_payload = payload

    def append_cleanup(self) -> None:
        if self._cleanup_payload is not None:
            self.append("worktree.cleaned", self._cleanup_payload)

    def record_readback(self, relative_path: str) -> None:
        self._readback_paths.append(relative_path)

    def readback_paths(self) -> tuple[str, ...]:
        return tuple(self._readback_paths)

    def enforcement_observation(self) -> Observation:
        observed_at = SystemClock().now()
        nonzero_paid = sum(
            item.paid_cost_class is not PaidCostClass.ZERO_PAID
            for item in self._allowed_effects
        )
        later_effects = sum(
            item.operation in _FORBIDDEN_LATER_EFFECTS for item in self._allowed_effects
        )
        return Observation(
            id=f"observation-{uuid4()}",
            execution_id=self._execution_id,
            source=SourceRef(
                locator=f"operator-effect-audit://{self._execution_id}",
                authority="OPERATOR_EFFECT_AUDIT",
                retrieved_at=observed_at,
            ),
            observed_at=observed_at,
            facts={
                "nonzero_paid_allowed_count": nonzero_paid,
                "later_effect_allowed_count": later_effects,
            },
            artifact_refs=(),
        )


class _AuditedPolicyGate:
    def __init__(self, rules: RulePolicyGate, trail: _AuditTrail) -> None:
        self._rules = rules
        self._trail = trail

    def decide(
        self,
        effect: EffectRequest,
        current_authority: AuthorityContext,
    ) -> PolicyDecision:
        decision = self._rules.decide(effect, current_authority)
        self._trail.record_policy(effect, decision)
        return decision


def coding_spec(
    goal: str,
    *,
    base_head: str,
    expected_content_sha256: str,
) -> ExecutionSpec:
    outcome = ExpectedOutcome(
        "verified-coding-change",
        "The requested code behavior and expected content digest "
        f"{expected_content_sha256} are verified without changing the original checkout",
    )
    conditions = (
        ("repository-base", "GIT_REPOSITORY", "head", base_head),
        (
            "applied-change",
            "LOCAL_FILESYSTEM",
            "change_set_matches",
            True,
        ),
        ("diff-scope", "GIT_DIFF", "within_scope", True),
        ("targeted-test", "TRUSTED_TEST", "passed", True),
        ("regression-test", "TRUSTED_TEST", "passed", True),
        ("original-checkout", "GIT_REPOSITORY", "preserved", True),
    )
    criteria = tuple(
        SuccessCriterion(
            id=criterion_id,
            description=criterion_id.replace("-", " "),
            critical=True,
            outcome_id=outcome.id,
            observable_condition=ObservableCondition(
                source_kind=source,
                fact_key=fact_key,
                operator="equals",
                expected_value=expected,
            ),
            required_method=VerificationMethod.DIRECT_OBSERVATION,
        )
        for criterion_id, source, fact_key, expected in conditions
    )
    return ExecutionSpec(
        id="m2-verified-coding",
        goal=goal,
        expected_outcome=outcome,
        success_criteria=criteria,
        constraints=(
            Constraint(
                ConstraintKind.HARD,
                "Required paid monetary cost remains zero",
                "user",
                participation=ConstraintParticipation.CRITICAL_RUNTIME,
                proof_mechanism=ConstraintProofMechanism.DETERMINISTIC_ENFORCEMENT,
                observable_condition=ObservableCondition(
                    "OPERATOR_EFFECT_AUDIT",
                    "nonzero_paid_allowed_count",
                    "equals",
                    0,
                ),
                required_method=VerificationMethod.DETERMINISTIC,
            ),
            Constraint(
                ConstraintKind.HARD,
                "No promotion, commit, push, pull request, or deployment occurs",
                "user",
                participation=ConstraintParticipation.CRITICAL_RUNTIME,
                proof_mechanism=ConstraintProofMechanism.DETERMINISTIC_ENFORCEMENT,
                observable_condition=ObservableCondition(
                    "OPERATOR_EFFECT_AUDIT",
                    "later_effect_allowed_count",
                    "equals",
                    0,
                ),
                required_method=VerificationMethod.DETERMINISTIC,
            ),
        ),
        resource_limits=ResourceLimits(1, 0, 180.0, 6.0),
        version=1,
    )


def run_verified_coding(
    goal: str,
    repository: Path,
    allowed_paths: tuple[str, ...],
    target_test: str,
) -> ExecutionResult:
    if not isinstance(goal, str) or not goal.strip():
        raise ValueError("coding goal must be non-empty text")
    if not allowed_paths:
        raise ValueError("at least one allowed path is required")
    normalized_paths = tuple(_normalized_user_path(item) for item in allowed_paths)
    if len(set(normalized_paths)) != len(normalized_paths):
        raise ValueError("allowed paths must be unique")
    if _FIXTURE_EXPECTED_PATH not in normalized_paths:
        raise ValueError(
            "deterministic fixture profile requires login.py in allowed paths"
        )
    if not isinstance(target_test, str) or _DOTTED_TEST.fullmatch(target_test) is None:
        raise ValueError("target test must be a conservative dotted unittest ID")

    repository_root = Path(repository).absolute()
    replacement_digest = _sha256_text(_FIXTURE_REPLACEMENT)
    execution_id = f"m2-fixture-{uuid4()}"
    task_digest = _sha256_text(
        "\0".join(
            (
                goal,
                str(repository_root),
                *normalized_paths,
                target_test,
                replacement_digest,
            )
        )
    )
    with tempfile.TemporaryDirectory(prefix="pao-operator-coding-") as directory:
        operator_root = Path(directory).resolve()
        worktree = operator_root / "worktree"
        provider = DeterministicFixtureProvider(
            "deterministic-fixture",
            "1",
            output_factory=lambda request: _fixture_proposal(
                request.repository_context,
                _FIXTURE_EXPECTED_PATH,
                _FIXTURE_REPLACEMENT,
            ),
        )
        model_capability = ModelGenerateCapability(
            provider,
            account="deterministic-fixture",
            paid_cost_class=PaidCostClass.ZERO_PAID,
        )
        authority = AuthorityContext(
            execution_id=execution_id,
            current_user_grants=(
                UserGrant(
                    "git.repository.inspect",
                    str(repository_root),
                    None,
                    None,
                    None,
                ),
                UserGrant(
                    "git.worktree.create",
                    str(worktree),
                    task_digest,
                    None,
                    _WORKTREE_CONSEQUENCES,
                ),
                UserGrant(
                    "filesystem.repository_context_read",
                    str(worktree),
                    None,
                    None,
                    None,
                ),
                UserGrant(
                    "model.generate",
                    "provider://deterministic-fixture",
                    None,
                    "deterministic-fixture",
                    None,
                ),
            ),
            project_policy_refs=("m2-zero-paid-fixture",),
            project_policy=ProjectPolicy(
                filesystem_roots=(str(worktree),),
                allowed_working_state_operations=(
                    "filesystem.read",
                    "filesystem.write",
                    "shell.test",
                    "git.diff",
                ),
                require_zero_paid_cost=True,
            ),
        )
        return run_coding(
            CodingTask(
                goal=goal,
                repository=repository_root,
                worktree=worktree,
                allowed_paths=normalized_paths,
                expected_path=_FIXTURE_EXPECTED_PATH,
                expected_content_sha256=replacement_digest,
                authority=authority,
                targeted_test=TrustedTestCommand(
                    "targeted-python-unittest",
                    ("python3", "-B", "-m", "unittest", target_test, "-v"),
                    10.0,
                    256 * 1024,
                ),
                regression_test=TrustedTestCommand(
                    "python-unittest-regression",
                    (
                        "python3",
                        "-B",
                        "-m",
                        "unittest",
                        "discover",
                        "-s",
                        "tests",
                        "-v",
                    ),
                    10.0,
                    256 * 1024,
                ),
                event_database=operator_root / "events.sqlite3",
                task_digest=task_digest,
                worker=ConstrainedCodingWorker(
                    max_task_context_bytes=64 * 1024,
                    max_repository_context_bytes=64 * 1024,
                ),
                model_capability=model_capability,
            )
        )


def run_coding(task: CodingTask) -> ExecutionResult:
    store = SqliteEventStore(task.event_database)
    trail = _AuditTrail(store, task.authority.execution_id)
    try:
        source_before = _inspect_repository(
            task.repository,
            task.authority,
            trail,
        )
    except RepositoryRejected as error:
        result = _direct_result(
            ExecutionStatus.FAILED,
            VerificationStatus.UNVERIFIED,
            f"Repository precondition failed: {error}.",
        )
        return _finish(store, trail, result)

    spec = coding_spec(
        task.goal,
        base_head=source_before.head,
        expected_content_sha256=task.expected_content_sha256,
    )
    if check_spec(spec):
        store.close()
        raise ValueError("coding specification is structurally invalid")
    trail.append(
        "repository.inspected",
        {
            "repository_ref": f"git-repository://{source_before.root}",
            "base_revision": source_before.head,
            "status_sha256": _sha256_text(source_before.status),
            "tree_sha256": source_before.tree_digest,
            "policy_decision_ref": trail.policy_ref("git.repository.inspect"),
        },
    )
    store.save_snapshot(
        ExecutionSnapshot(
            task.authority.execution_id,
            ExecutionStatus.RUNNING,
            VerificationStatus.NOT_CHECKED,
            spec.version,
            1,
        )
    )

    worktree_capability = GitWorktreeCapability(source_before, task.worktree)
    worktree_request = CapabilityRequest(
        "git.worktree.create",
        str(task.worktree),
        {
            "source_root": str(source_before.root),
            "base_revision": source_before.head,
            "task_digest": task.task_digest,
            "consequences_digest": _WORKTREE_CONSEQUENCES,
        },
    )
    worktree_broker = EffectBroker.with_capabilities(
        {"git.worktree.create": worktree_capability},
        policy_gate=_AuditedPolicyGate(RulePolicyGate(), trail),
    )
    try:
        worktree_receipt = worktree_broker.invoke(
            "git.worktree.create",
            worktree_request,
            task.authority,
        )
    except Exception as error:
        cleanup = worktree_capability.cleanup()
        trail.record_cleanup(cleanup.succeeded, cleanup.retained_path)
        result = _direct_result(
            ExecutionStatus.FAILED,
            (
                VerificationStatus.UNVERIFIED
                if cleanup.succeeded
                else VerificationStatus.VIOLATED
            ),
            f"Disposable worktree preparation failed: {error}.",
        )
        return _finish(store, trail, result)
    if worktree_receipt.observation is None:
        result = _direct_result(
            ExecutionStatus.FAILED,
            VerificationStatus.UNVERIFIED,
            "Disposable worktree creation was not authorized.",
        )
        return _finish(store, trail, result)
    trail.append(
        "worktree.created",
        {
            "worktree_ref": f"git-worktree://{task.worktree.resolve()}",
            "base_revision": source_before.head,
            "policy_decision_ref": worktree_receipt.invocation_id,
        },
    )

    try:
        try:
            outcome = _run_in_worktree(task, spec, source_before, trail)
        except (MalformedProposalError, ValueError, RuntimeError, OSError) as error:
            outcome = _WorkingOutcome(
                (),
                _direct_result(
                    ExecutionStatus.FAILED,
                    VerificationStatus.UNVERIFIED,
                    f"Disposable coding execution failed conservatively: {error}.",
                ),
            )
    finally:
        cleanup = worktree_capability.cleanup()
        trail.record_cleanup(cleanup.succeeded, cleanup.retained_path)
    if not cleanup.succeeded:
        result = _direct_result(
            ExecutionStatus.FAILED,
            VerificationStatus.VIOLATED,
            f"Disposable worktree cleanup failed: {cleanup.message}.",
        )
        return _finish(store, trail, result)

    try:
        source_after = _inspect_repository(
            task.repository,
            task.authority,
            trail,
        )
        preserved = source_after == source_before
    except RepositoryRejected:
        source_after = None
        preserved = False
    trail.append(
        "original_tree.observed",
        {
            "repository_ref": f"git-repository://{source_before.root}",
            "before_head": source_before.head,
            "after_head": None if source_after is None else source_after.head,
            "before_tree_sha256": source_before.tree_digest,
            "after_tree_sha256": (
                None if source_after is None else source_after.tree_digest
            ),
            "preserved": preserved,
            "policy_decision_ref": trail.policy_ref("git.repository.inspect"),
        },
    )
    if not preserved:
        result = _direct_result(
            ExecutionStatus.FAILED,
            VerificationStatus.VIOLATED,
            "The original checkout changed during disposable coding execution.",
        )
        return _finish(store, trail, result)

    if outcome.direct_result is not None:
        return _finish(store, trail, outcome.direct_result)

    preservation = _repository_observation(
        task.authority.execution_id,
        source_after,
        {"preserved": True},
    )
    preservation_evidence = _evidence(spec, "original-checkout", preservation)
    evidence = outcome.evidence + (preservation_evidence,)
    enforcement_observation = trail.enforcement_observation()
    constraint_evidence = tuple(
        constraint_evidence_from_observation(
            constraint,
            enforcement_observation,
            evidence_id=f"constraint-evidence-{index}-{enforcement_observation.id}",
            producer="verified-coding-workflow",
            scope=spec.id,
        )
        for index, constraint in enumerate(spec.constraints, start=1)
        if constraint.participation is ConstraintParticipation.CRITICAL_RUNTIME
    )
    report = verify(
        spec,
        evidence,
        constraint_evidence=constraint_evidence,
        execution_id=task.authority.execution_id,
    )
    result = ExecutionResult(
        execution_status=ExecutionStatus.COMPLETED,
        verification_status=report.status,
        result_card=present_result(
            ExecutionStatus.COMPLETED,
            report,
            include_details=True,
        ),
        evidence_refs=tuple(item.id for item in evidence)
        + tuple(item.id for item in constraint_evidence),
    )
    return _finish(store, trail, result, report=report)


def _run_in_worktree(
    task: CodingTask,
    spec: ExecutionSpec,
    source_before: RepositorySnapshot,
    trail: _AuditTrail,
) -> _WorkingOutcome:
    working_root = task.worktree.resolve()
    working_authority = task.authority
    base_observation = _repository_observation(
        task.authority.execution_id,
        source_before,
        {"head": source_before.head},
    )
    base_evidence = _evidence(spec, "repository-base", base_observation)
    evidence: list[Evidence] = [base_evidence]

    reproduction = _run_test(
        task.targeted_test,
        working_root,
        working_authority,
        trail,
        phase="reproduction",
    )
    if reproduction.facts["timed_out"] or reproduction.facts["output_truncated"]:
        return _WorkingOutcome(
            tuple(evidence),
            _direct_result(
                ExecutionStatus.FAILED,
                VerificationStatus.UNVERIFIED,
                "The reproduction test did not produce a bounded result.",
            ),
        )
    if reproduction.facts["passed"]:
        return _WorkingOutcome(
            tuple(evidence),
            _direct_result(
                ExecutionStatus.FAILED,
                VerificationStatus.UNVERIFIED,
                "The required pre-change behavioral failure was not reproduced.",
            ),
        )

    files = _observe_allowed_files(
        working_root,
        task.allowed_paths,
        working_authority,
        trail,
    )
    if task.worker is not None:
        if task.model_capability is None:
            return _WorkingOutcome(
                tuple(evidence),
                _direct_result(
                    ExecutionStatus.FAILED,
                    VerificationStatus.UNVERIFIED,
                    "The selected worker has no brokered model capability.",
                ),
            )
        model_request = task.worker.prepare_request(
            task.goal,
            _repository_context(files),
        )
        model_broker = EffectBroker.with_capabilities(
            {"model.generate": task.model_capability},
            policy_gate=_AuditedPolicyGate(RulePolicyGate(), trail),
        )
        model_receipt = model_broker.invoke(
            "model.generate",
            task.model_capability.request_for(model_request),
            working_authority,
        )
        if model_receipt.observation is None:
            return _WorkingOutcome(
                tuple(evidence),
                _direct_result(
                    ExecutionStatus.FAILED,
                    VerificationStatus.UNVERIFIED,
                    "The model generation effect was denied before provider execution.",
                ),
            )
        trail.append(
            "worker.started",
            {
                "provider_id": model_receipt.observation.facts["provider_id"],
                "provider_version": model_receipt.observation.facts[
                    "provider_version"
                ],
                "attempt": model_receipt.observation.facts["attempt"],
                "policy_decision_ref": model_receipt.invocation_id,
                "context_policy_decision_ref": trail.policy_ref(
                    "filesystem.repository_context_read"
                ),
            },
        )
        attempt = task.worker.parse_observation(model_receipt.observation)
        if attempt.failure is not None:
            return _WorkingOutcome(tuple(evidence), attempt.failure)
        if attempt.proposal is None:
            return _WorkingOutcome(
                tuple(evidence),
                _direct_result(
                    ExecutionStatus.FAILED,
                    VerificationStatus.UNVERIFIED,
                    "The selected worker returned no proposal.",
                ),
            )
        changes = validate_proposal(
            attempt.proposal,
            allowed_paths=task.allowed_paths,
            files=files,
        )
        trail.append(
            "worker.proposal_received",
            _proposal_event_payload(changes),
        )
    else:
        changes = _validate_scripted_changes(
            task.scripted_changes,
            allowed_paths=task.allowed_paths,
            files=files,
        )
    if changes:
        writer = ControlledFileWriter(
            trusted_targets=tuple(working_root / item.relative_path for item in changes),
            trusted_roots=(working_root,),
            clock=SystemClock(),
        )
        broker = EffectBroker.with_capabilities(
            {"filesystem.write": writer},
            policy_gate=_AuditedPolicyGate(
                RulePolicyGate(trusted_working_state_roots=(working_root,)),
                trail,
            ),
        )
        for change in changes:
            target = working_root / change.relative_path
            base_observation = _run_readback(
                target,
                working_root,
                working_authority,
                trail,
            )
            current_digest = base_observation.facts["content_sha256"]
            if current_digest != change.base_sha256:
                raise ValueError(f"stale base digest for {change.relative_path}")
            receipt = broker.invoke(
                "filesystem.write",
                CapabilityRequest(
                    "filesystem.write",
                    str(target),
                    {
                        "content": change.replacement_text,
                        "allowed_root": str(working_root),
                        "account": None,
                        "consequences_digest": _WRITE_CONSEQUENCES,
                    },
                ),
                working_authority,
            )
            if receipt.observation is None:
                return _WorkingOutcome(
                    tuple(evidence),
                    _direct_result(
                        ExecutionStatus.FAILED,
                        VerificationStatus.UNVERIFIED,
                        "A validated change was denied before mutation.",
                    ),
                )
            trail.append(
                "change.applied",
                {
                    "path": change.relative_path,
                    "before_sha256": current_digest,
                    "after_sha256": receipt.observation.facts["content_sha256"],
                    "read_policy_decision_ref": trail.policy_ref("filesystem.read"),
                    "policy_decision_ref": receipt.invocation_id,
                },
            )
    targeted = _run_test(
        task.targeted_test,
        working_root,
        working_authority,
        trail,
        phase="targeted",
    )
    regression = _run_test(
        task.regression_test,
        working_root,
        working_authority,
        trail,
        phase="regression",
    )
    if any(
        observation.facts["timed_out"]
        or observation.facts["output_truncated"]
        for observation in (targeted, regression)
    ):
        return _WorkingOutcome(
            tuple(evidence),
            _direct_result(
                ExecutionStatus.FAILED,
                VerificationStatus.UNVERIFIED,
                "A required post-change test did not produce bounded evidence.",
            ),
        )

    final_readback = _run_change_set_readback(
        task,
        changes,
        working_root,
        working_authority,
        trail,
    )

    diff_observation = _run_diff(working_root, working_authority, trail)
    intended_paths = tuple(change.relative_path for change in changes)
    scope = evaluate_diff_scope(diff_observation, intended_paths)
    scoped_observation = replace(
        diff_observation,
        id=f"observation-{uuid4()}",
        facts={**diff_observation.facts, "within_scope": scope.within_scope},
    )
    trail.append(
        "diff.observed",
        {
            "changed_paths": list(scope.changed_paths),
            "unexpected_paths": list(scope.unexpected_paths),
            "binary_paths": list(scope.binary_paths),
            "uninspectable_paths": list(scope.uninspectable_paths),
            "within_scope": scope.within_scope,
            "diff_sha256": scoped_observation.facts["diff_sha256"],
            "policy_decision_ref": trail.policy_ref("git.diff"),
        },
    )

    final_items = (
        (_evidence(spec, "applied-change", final_readback), final_readback),
        (_evidence(spec, "diff-scope", scoped_observation), scoped_observation),
        (_evidence(spec, "targeted-test", targeted), targeted),
        (_evidence(spec, "regression-test", regression), regression),
    )
    for item, observation in final_items:
        evidence.append(item)
    return _WorkingOutcome(tuple(evidence), None)


def _run_test(
    command: TrustedTestCommand,
    root: Path,
    authority: AuthorityContext,
    trail: _AuditTrail,
    *,
    phase: str,
) -> Observation:
    capability = TrustedTestCapability(
        command,
        root,
        BoundedProcessRunner(root),
        SystemClock(),
    )
    broker = EffectBroker.with_capabilities(
        {"shell.test": capability},
        policy_gate=_AuditedPolicyGate(
            RulePolicyGate(trusted_working_state_roots=(root,)),
            trail,
        ),
    )
    receipt = broker.invoke(
        "shell.test",
        CapabilityRequest("shell.test", str(root), {"command_id": command.id}),
        authority,
    )
    if receipt.observation is None:
        raise ValueError("trusted test execution was denied")
    observation = receipt.observation
    trail.append(
        "test.executed",
        {
            "phase": phase,
            "command_id": observation.facts["command_id"],
            "command_digest": trail.effect_description(
                "shell.test"
            ).payload_digest,
            "passed": observation.facts["passed"],
            "exit_code": observation.facts["exit_code"],
            "timed_out": observation.facts["timed_out"],
            "output_truncated": observation.facts["output_truncated"],
            "descendants_terminated": observation.facts[
                "descendants_terminated"
            ],
            "stdout_sha256": observation.facts["stdout_sha256"],
            "stderr_sha256": observation.facts["stderr_sha256"],
            "policy_decision_ref": receipt.invocation_id,
        },
    )
    return observation


def _run_diff(
    root: Path,
    authority: AuthorityContext,
    trail: _AuditTrail,
) -> Observation:
    broker = EffectBroker.with_capabilities(
        {"git.diff": GitDiffCapability(root, SystemClock())},
        policy_gate=_AuditedPolicyGate(
            RulePolicyGate(trusted_working_state_roots=(root,)),
            trail,
        ),
    )
    receipt = broker.invoke(
        "git.diff",
        CapabilityRequest("git.diff", str(root), {}),
        authority,
    )
    if receipt.observation is None:
        raise ValueError("Git diff observation was denied")
    return receipt.observation


def _run_readback(
    target: Path,
    root: Path,
    authority: AuthorityContext,
    trail: _AuditTrail,
) -> Observation:
    broker = EffectBroker.with_capabilities(
        {
            "filesystem.read": FileContentCapability(
                target,
                root,
                SystemClock(),
            )
        },
        policy_gate=_AuditedPolicyGate(
            RulePolicyGate(trusted_working_state_roots=(root,)),
            trail,
        ),
    )
    receipt = broker.invoke(
        "filesystem.read",
        CapabilityRequest("filesystem.read", str(target), {}),
        authority,
    )
    if receipt.observation is None:
        raise ValueError("final filesystem readback was denied")
    return receipt.observation


def _run_change_set_readback(
    task: CodingTask,
    changes: tuple[CodeChange, ...],
    root: Path,
    authority: AuthorityContext,
    trail: _AuditTrail,
) -> Observation:
    expected = {
        change.relative_path: _sha256_text(change.replacement_text)
        for change in changes
    }
    expected[task.expected_path] = task.expected_content_sha256
    observations: list[Observation] = []
    matches = bool(changes)
    for relative_path in sorted(expected):
        observation = _run_readback(
            root / relative_path,
            root,
            authority,
            trail,
        )
        observations.append(observation)
        observed_digest = observation.facts["content_sha256"]
        matches = matches and observed_digest == expected[relative_path]
        trail.record_readback(relative_path)

    observed_at = max(item.observed_at for item in observations)
    return Observation(
        id=f"observation-{uuid4()}",
        execution_id=task.authority.execution_id,
        source=SourceRef(
            locator=f"local-change-set://{root}",
            authority="LOCAL_FILESYSTEM",
            retrieved_at=observed_at,
        ),
        observed_at=observed_at,
        facts={
            "change_set_matches": matches,
            "observed_paths": sorted(expected),
            "component_observation_ids": [item.id for item in observations],
        },
        artifact_refs=tuple(
            artifact
            for observation in observations
            for artifact in observation.artifact_refs
        ),
    )


def _observe_allowed_files(
    root: Path,
    allowed_paths: tuple[str, ...],
    authority: AuthorityContext,
    trail: _AuditTrail,
) -> tuple[RepositoryFile, ...]:
    capability = RepositoryContextReadCapability(
        root,
        allowed_paths,
        max_total_bytes=_MAX_REPOSITORY_CONTEXT_BYTES,
        clock=SystemClock(),
    )
    receipt = EffectBroker.with_capabilities(
        {"filesystem.repository_context_read": capability},
        policy_gate=_AuditedPolicyGate(
            RulePolicyGate(trusted_working_state_roots=(root,)),
            trail,
        ),
    ).invoke(
        "filesystem.repository_context_read",
        CapabilityRequest(
            "filesystem.repository_context_read",
            str(root),
            {},
        ),
        authority,
    )
    if receipt.observation is None:
        raise PermissionError("repository context read was denied")
    raw_files = receipt.observation.facts.get("files")
    if not isinstance(raw_files, list):
        raise ValueError("repository context observation is malformed")
    files: list[RepositoryFile] = []
    for item in raw_files:
        if not isinstance(item, dict):
            raise ValueError("repository context file entry is malformed")
        relative_path = item.get("relative_path")
        digest = item.get("sha256")
        content = item.get("content")
        if not all(isinstance(value, str) for value in (relative_path, digest, content)):
            raise ValueError("repository context file fields are malformed")
        files.append(RepositoryFile(relative_path, digest, content))
    return tuple(files)


def _inspect_repository(
    root: Path,
    authority: AuthorityContext,
    trail: _AuditTrail,
) -> RepositorySnapshot:
    capability = GitRepositoryInspectionCapability(root, SystemClock())
    receipt = EffectBroker.with_capabilities(
        {"git.repository.inspect": capability},
        policy_gate=_AuditedPolicyGate(RulePolicyGate(), trail),
    ).invoke(
        "git.repository.inspect",
        CapabilityRequest("git.repository.inspect", str(root.absolute()), {}),
        authority,
    )
    if receipt.observation is None:
        raise PermissionError("repository inspection was denied")
    facts = receipt.observation.facts
    values = tuple(facts.get(key) for key in ("root", "head", "status", "tree_digest"))
    if not all(isinstance(value, str) for value in values):
        raise ValueError("repository inspection observation is malformed")
    root_value, head, status, tree_digest = values
    return RepositorySnapshot(Path(root_value), head, status, tree_digest)


def _validate_scripted_changes(
    changes: tuple[CodeChange, ...],
    *,
    allowed_paths: tuple[str, ...],
    files: tuple[RepositoryFile, ...],
) -> tuple[CodeChange, ...]:
    proposal = WorkerProposal(
        candidate_spec=None,
        proposed_steps=(),
        capability_requests=tuple(
            CapabilityRequest(
                "filesystem.write",
                change.relative_path,
                {
                    "content": change.replacement_text,
                    "base_sha256": change.base_sha256,
                },
            )
            for change in changes
        ),
    )
    if not changes:
        return ()
    return validate_proposal(proposal, allowed_paths=allowed_paths, files=files)


def _repository_context(files: tuple[RepositoryFile, ...]) -> str:
    return "\n".join(
        f"FILE {item.relative_path} SHA256 {item.sha256}\n{item.content}"
        for item in files
    )


def _proposal_event_payload(changes: tuple[CodeChange, ...]) -> Mapping:
    material = tuple(
        {
            "relative_path": change.relative_path,
            "base_sha256": change.base_sha256,
            "replacement_sha256": _sha256_text(change.replacement_text),
        }
        for change in changes
    )
    return {
        "proposal_sha256": _sha256_text(
            json.dumps(material, sort_keys=True, separators=(",", ":"))
        ),
        "relative_paths": [change.relative_path for change in changes],
        "file_count": len(changes),
        "replacement_bytes": sum(
            len(change.replacement_text.encode("utf-8")) for change in changes
        ),
    }


def _normalized_user_path(value: str) -> str:
    if not isinstance(value, str):
        raise ValueError("allowed paths must be text")
    candidate = PurePosixPath(value)
    if (
        not value
        or "\\" in value
        or candidate.is_absolute()
        or ".." in candidate.parts
        or candidate.as_posix() != value
    ):
        raise ValueError("allowed paths must be normalized relative paths")
    return value


def _fixture_proposal(
    repository_context: str,
    relative_path: str,
    replacement: str,
) -> str:
    header = re.search(
        rf"^FILE {re.escape(relative_path)} SHA256 ([0-9a-f]{{64}})$",
        repository_context,
        re.MULTILINE,
    )
    if header is None:
        raise ValueError("fixture proposal path is absent from bounded context")
    return json.dumps(
        {
            "candidate_spec": None,
            "proposed_steps": [],
            "capability_requests": [
                {
                    "operation": "filesystem.write",
                    "target": relative_path,
                    "payload": {
                        "content": replacement,
                        "base_sha256": header.group(1),
                    },
                }
            ],
        },
        sort_keys=True,
        separators=(",", ":"),
    )


def _repository_observation(
    execution_id: str,
    snapshot: RepositorySnapshot,
    facts: Mapping,
) -> Observation:
    observed_at = SystemClock().now()
    return Observation(
        id=f"observation-{uuid4()}",
        execution_id=execution_id,
        source=SourceRef(
            locator=f"git-repository://{snapshot.root}",
            authority="GIT_REPOSITORY",
            retrieved_at=observed_at,
        ),
        observed_at=observed_at,
        facts=facts,
        artifact_refs=(
            f"git:{snapshot.head}",
            f"tree-sha256:{snapshot.tree_digest}",
        ),
    )


def _evidence(
    spec: ExecutionSpec,
    criterion_id: str,
    observation: Observation,
) -> Evidence:
    criterion = next(item for item in spec.success_criteria if item.id == criterion_id)
    return evidence_from_observation(
        criterion,
        observation,
        evidence_id=f"evidence-{observation.id}",
        producer="verified-coding-workflow",
        scope=spec.id,
    )


def _direct_result(
    execution: ExecutionStatus,
    verification: VerificationStatus,
    reason: str,
) -> ExecutionResult:
    return ExecutionResult(
        execution_status=execution,
        verification_status=verification,
        result_card=ResultCard(
            result=(
                "Verification violated"
                if verification is VerificationStatus.VIOLATED
                else "Could not complete verified coding"
            ),
            reason=reason,
            verification=verification.value,
            impact="The requested coding outcome is not established.",
            next_action="Review the failed invariant before continuing.",
        ),
        evidence_refs=(),
    )


def _record_result(
    store: SqliteEventStore,
    trail: _AuditTrail,
    result: ExecutionResult,
    report: VerificationReport | None,
) -> None:
    trail.append(
        "coding.verification_result",
        {
            "execution_status": result.execution_status.value,
            "verification_status": result.verification_status.value,
            "evidence_refs": list(result.evidence_refs),
            "criteria": []
            if report is None
            else [
                {
                    "criterion_id": item.criterion_id,
                    "status": item.status.value,
                    "evidence_ids": list(item.evidence_ids),
                }
                for item in report.criteria
            ],
            "constraints": []
            if report is None
            else [
                {
                    "statement_sha256": _sha256_text(item.constraint.statement),
                    "status": item.status.value,
                    "evidence_ids": list(item.evidence_ids),
                }
                for item in report.constraints
            ],
            "readback_paths": list(trail.readback_paths()),
        },
    )
    trail.append_cleanup()
    store.save_snapshot(
        ExecutionSnapshot(
            trail.execution_id,
            result.execution_status,
            result.verification_status,
            1,
            1,
        )
    )


def _finish(
    store: SqliteEventStore,
    trail: _AuditTrail,
    result: ExecutionResult,
    *,
    report: VerificationReport | None = None,
) -> ExecutionResult:
    _record_result(store, trail, result, report)
    store.close()
    return result


def _sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()
