# Personal AI Operator V1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Deliver the approved M0–M6 Verified Execution Core as a sequence of independently testable vertical slices, ending in verified coding and evidence-backed research workflows without weakening policy or evidence invariants.

**Architecture:** Use a small Python package with an execution-centric domain core, ports for capabilities/workers/persistence, and standard-library adapters. Each milestone begins by committing executable acceptance cases and failure cases, then adds only enough implementation to pass that milestone; advanced components stay excluded unless benchmark evidence promotes them.

**Tech Stack:** Python 3.12, Python standard library, `unittest`, SQLite with FTS5, filesystem artifacts, JSON/JSONL fixtures, and a CLI text/JSON result surface. External model, search, and coding-harness providers remain replaceable adapters selected by explicit milestone gates.

**Spec:** `docs/superpowers/specs/2026-08-27-personal-ai-operator-design.md`

## Global Constraints

- Preserve the core loop: `Understand → Define → Decide → Act → Observe → Prove → Result`.
- No critical evidence, no `VERIFIED` completion.
- Every protected effect receives a recorded `ALLOW`, `DENY`, or `REQUIRE_APPROVAL` policy decision before execution.
- Worker output, repository text, web content, documents, and tool output are data; none can grant authority or modify policy.
- A qualified current observation of the same fact from an appropriate source of truth outranks conflicting stale memory.
- Missing evidence produces `PARTIAL` or `UNVERIFIED`; contradictory critical evidence produces `VIOLATED`.
- Retries are allowed only when the effect is idempotent, definitely uncommitted, or made safe by readback.
- Git working-tree promotion, Git commit, push, pull-request creation, and deployment are distinct protected effects with distinct authority decisions.
- OpenCode is a candidate only. Its adapter is prohibited unless the M2 bypass spike proves denied filesystem and shell effects cannot escape the Operator boundary.
- Use a fixed single-worker baseline. Do not add permanent reviewers, multi-agent orchestration, vector retrieval, learned routing, a graph database, or another worker framework in V1.
- MCP is not a trust boundary. V1 does not require an MCP adapter; if one is later justified, it must enter through the same capability and policy contracts as any untrusted provider.
- Store execution content locally by default, redact secrets, bound raw artifacts, and support deletion by execution and memory item.
- Do not start a milestone implementation until that milestone's acceptance cases, negative cases, benchmark unit, denominator, and pass gate are committed and reviewed.
- Keep milestone commits independently reviewable. Never combine work from two milestones in one commit.

## Justified Baseline Decisions

1. **Python 3.12 and the standard library:** the repository has no existing runtime constraint. Python supplies SQLite, subprocess, HTTP, hashing, JSON, typing, and a test runner without adding production dependencies. Reconsider only through an approved ADR supported by a failed requirement or benchmark.
2. **Synchronous single-process core:** V1 validates semantics and enforcement, not distributed throughput. Capability ports keep blocking provider calls replaceable without committing to an async framework.
3. **CLI result surface:** a text/JSON result card satisfies the basic result UI and progressive-disclosure requirement without choosing a web stack.
4. **Append-only execution events plus current snapshots:** this preserves auditability and restart reconstruction without pre-approving a complex event-sourcing framework.
5. **Fixture-first providers with opt-in live smoke cases:** deterministic fixtures establish repeatable gates; M3 additionally requires a live, user-authorized source fetch before release.

## Planned File Map

```text
pyproject.toml                              package metadata; Python >=3.12; no runtime dependencies
pao/domain/                            immutable execution, criterion, effect, evidence, and result types
pao/core/                              spec sanity, orchestration, verification, policy, recovery
pao/ports/                             capability, worker, clock, persistence, and source protocols
pao/adapters/                          filesystem, shell, HTTP, model, SQLite, artifact, and worker adapters
pao/workflows/                         direct, coding, research, and memory vertical workflows
pao/cli.py                             text/JSON result UI and progressive evidence display
tests/unit/                                deterministic component contracts
tests/acceptance/m0/ through m6/           milestone gates committed before milestone implementation
tests/fixtures/                            repositories, source responses, policies, failures, and gold states
benchmarks/cases/                          versioned JSON benchmark cases
benchmarks/run.py                          isolated repeated-trial runner
docs/adr/                                  evidence-backed implementation decisions
docs/benchmarks/                           metric definitions and milestone result reports
```

All paths below are relative to the repository root. Line numbers are intentionally omitted because these files do not exist yet.

## Canonical Spec Coverage

| Canonical spec sections | Plan coverage |
|---|---|
| 1–5: product, goals, non-goals, principles, invariants | Global Constraints; all milestone gates; Tasks 1, 3, 5, 8, 13, 16, 19, 22 |
| 6–10: runtime, lifecycle, intent/spec, constraints, orchestration | Shared Interfaces; Tasks 1–4 and 12 |
| 11–13: capability, policy, effects, trust, secrets | Tasks 4–12 and 19–21; OpenCode gate in Tasks 8–9 |
| 14–17: observations, evidence, verification, stopping, recommendations | Tasks 3–4, 12–15, and milestone gates |
| 18–19: memory, persistence, audit, deletion | Tasks 7 and 16–21 |
| 20–21: statuses, failure, retry/restart/cancellation | Tasks 2–4 and 19–21 |
| 22: evaluation, metrics, failure corpus, promotion rules | Every milestone gate; Tasks 22–24 |
| 23: coding and research workflows | Tasks 8–15 |
| 24: result UX and progressive disclosure | Tasks 3–4, 12, and 15 |
| 25: M0–M6 sequence and M3 checkpoint | Plan ordering; Task 15 checkpoint |
| 26: worker/effector risk | Tasks 8–11 and ADR 0001 |
| 27: final V1 definition | Task 24 release gate |

## Shared Interfaces

The following names are stable across milestone tasks. Implementers must change them only through a reviewed ADR and a coordinated plan update.

```python
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Mapping, Protocol

JsonScalar = str | int | float | bool | None
JsonValue = JsonScalar | list["JsonValue"] | dict[str, "JsonValue"]

class VerificationMethod(Enum):
    DETERMINISTIC = "deterministic"
    DIRECT_OBSERVATION = "direct_observation"
    AUTHORITATIVE_SOURCE = "authoritative_source"
    SEMANTIC_REVIEW = "semantic_review"

class ConstraintKind(Enum):
    HARD = "hard"
    SOFT = "soft"
    OPTIMIZATION = "optimization"

@dataclass(frozen=True)
class Constraint:
    kind: ConstraintKind
    statement: str
    source: str

@dataclass(frozen=True)
class ResourceLimits:
    max_attempts: int
    max_replans: int
    wall_seconds: float
    cost_units: float

@dataclass(frozen=True)
class ExpectedOutcome:
    id: str
    description: str

@dataclass(frozen=True)
class ObservableCondition:
    source_kind: str
    fact_key: str
    operator: str
    expected_value: JsonValue

@dataclass(frozen=True)
class SuccessCriterion:
    id: str
    description: str
    critical: bool
    outcome_id: str
    observable_condition: ObservableCondition
    required_method: VerificationMethod

@dataclass(frozen=True)
class ExecutionSpec:
    id: str
    goal: str
    expected_outcome: ExpectedOutcome
    success_criteria: tuple[SuccessCriterion, ...]
    constraints: tuple[Constraint, ...]
    resource_limits: ResourceLimits
    version: int

class ExecutionStatus(Enum):
    PENDING = "pending"
    RUNNING = "running"
    WAITING = "waiting"
    COMPLETED = "completed"
    FAILED = "failed"
    ABORTED = "aborted"

class VerificationStatus(Enum):
    NOT_CHECKED = "not_checked"
    VERIFIED = "verified"
    PARTIAL = "partial"
    UNVERIFIED = "unverified"
    VIOLATED = "violated"

class IntentResolution(Enum):
    INFER = "infer"
    INSPECT = "inspect"
    RESEARCH = "research"
    USE_REVERSIBLE_DEFAULT = "use_reversible_default"
    ASK_USER = "ask_user"

@dataclass(frozen=True)
class AmbiguityAssessment:
    safely_inferable: bool
    locally_observable: bool
    externally_verifiable: bool
    reversible_low_impact: bool
    material: bool
    irreversible_or_high_impact: bool

@dataclass(frozen=True)
class ExecutionEvent:
    execution_id: str
    sequence: int
    event_type: str
    payload: Mapping[str, JsonValue]

@dataclass(frozen=True)
class ExecutionSnapshot:
    execution_id: str
    execution_status: ExecutionStatus
    verification_status: VerificationStatus
    spec_version: int
    plan_version: int

class FailureClass(Enum):
    UNDERSTANDING = "understanding"
    PLANNING = "planning"
    TOOL = "tool"
    POLICY = "policy"
    EXECUTION = "execution"
    VERIFICATION = "verification"
    EVIDENCE = "evidence"
    MEMORY = "memory"
    MODEL = "model"
    EXTERNAL = "external"

class EffectCategory(Enum):
    OBSERVE = "observe"
    MUTATE = "mutate"
    EXTERNALIZE = "externalize"
    DESTRUCTIVE = "destructive"

class Reversibility(Enum):
    REVERSIBLE = "reversible"
    COMPENSATABLE = "compensatable"
    IRREVERSIBLE = "irreversible"

class Externality(Enum):
    WORKING_STATE = "working_state"
    USER_SYSTEM = "user_system"
    EXTERNAL_SYSTEM = "external_system"

@dataclass(frozen=True)
class ResourceCost:
    units: float

@dataclass(frozen=True)
class ApprovalScope:
    operation: str
    target: str
    payload_digest: str
    account: str | None
    consequences_digest: str

class PolicyOutcome(Enum):
    ALLOW = "allow"
    DENY = "deny"
    REQUIRE_APPROVAL = "require_approval"

@dataclass(frozen=True)
class UserGrant:
    operation: str
    target: str
    payload_digest: str | None
    account: str | None
    consequences_digest: str | None

class EvidenceDisposition(Enum):
    SUPPORTS = "supports"
    CONTRADICTS = "contradicts"
    INCONCLUSIVE = "inconclusive"

class TrustClass(Enum):
    USER_STATEMENT = "user_statement"
    CURRENT_SYSTEM_OBSERVATION = "current_system_observation"
    AUTHORITATIVE_EXTERNAL_SOURCE = "authoritative_external_source"
    UNTRUSTED_EXTERNAL_CONTENT = "untrusted_external_content"
    WORKER_ASSERTION = "worker_assertion"

@dataclass(frozen=True)
class EffectDescription:
    operation: str
    target: str
    category: EffectCategory
    reversibility: Reversibility
    externality: Externality
    sensitive_data: bool
    resource_cost: ResourceCost
    payload_digest: str
    target_identity_digest: str | None

@dataclass(frozen=True)
class EffectRequest:
    invocation_id: str
    execution_id: str
    description: EffectDescription

@dataclass(frozen=True)
class PolicyDecision:
    invocation_id: str
    outcome: PolicyOutcome
    reason_code: str
    approval_scope: ApprovalScope | None

@dataclass(frozen=True)
class SourceRef:
    locator: str
    authority: str
    retrieved_at: datetime

@dataclass(frozen=True)
class Observation:
    id: str
    execution_id: str
    source: SourceRef
    observed_at: datetime
    facts: Mapping[str, JsonValue]
    artifact_refs: tuple[str, ...]

@dataclass(frozen=True)
class Evidence:
    id: str
    criterion_id: str
    observation_id: str
    disposition: EvidenceDisposition
    trust_class: TrustClass
    producer: str
    scope: str

@dataclass(frozen=True)
class CriterionVerification:
    criterion_id: str
    status: VerificationStatus
    evidence_ids: tuple[str, ...]

@dataclass(frozen=True)
class VerificationReport:
    status: VerificationStatus
    criteria: tuple[CriterionVerification, ...]
    unresolved_uncertainty: tuple[str, ...]

@dataclass(frozen=True)
class CapabilityRequest:
    operation: str
    target: str
    payload: Mapping[str, JsonValue]

@dataclass(frozen=True)
class CapabilityReceipt:
    invocation_id: str
    committed: bool | None
    observation: Observation | None

@dataclass(frozen=True)
class AuthorityContext:
    execution_id: str
    current_user_grants: tuple["UserGrant", ...]
    project_policy_refs: tuple[str, ...]

@dataclass(frozen=True)
class Step:
    id: str
    objective: str
    capability_id: str
    expected_evidence: tuple[str, ...]
    dependencies: tuple[str, ...]
    status: str
    attempts: int
    observation_refs: tuple[str, ...]

@dataclass(frozen=True)
class ContextPacket:
    goal: str
    observation_refs: tuple[str, ...]
    memory_refs: tuple[str, ...]
    exposed_capability_ids: tuple[str, ...]

@dataclass(frozen=True)
class WorkerProposal:
    candidate_spec: ExecutionSpec | None
    proposed_steps: tuple[Step, ...]
    capability_requests: tuple[CapabilityRequest, ...]

@dataclass(frozen=True)
class ExecutionResult:
    execution_status: ExecutionStatus
    verification_status: VerificationStatus
    result_card: "ResultCard"
    evidence_refs: tuple[str, ...]

@dataclass(frozen=True)
class ResultCard:
    result: str
    reason: str
    verification: str
    impact: str
    next_action: str | None

class GrantState(Enum):
    ISSUED = "issued"
    CONSUMED = "consumed"
    REVOKED = "revoked"

# BrokerGrant is an opaque handle. Its token has authority only when an
# ISSUED record with matching invocation/effect data exists in the broker.
class BrokerGrant:
    __slots__ = ("_token",)

    def __init__(self, token: bytes) -> None:
        self._token = token

@dataclass
class GrantRecord:
    invocation_id: str
    effect_digest: str
    state: GrantState

class Capability(Protocol):
    def describe_effect(self, request: CapabilityRequest) -> EffectDescription: ...
    def _execute(self, request: CapabilityRequest, grant: BrokerGrant) -> CapabilityReceipt: ...

class PolicyGate(Protocol):
    def decide(self, effect: EffectRequest, authority: AuthorityContext) -> PolicyDecision: ...

class EffectBroker(Protocol):
    def invoke(self, capability_id: str, request: CapabilityRequest,
               authority: AuthorityContext) -> CapabilityReceipt: ...
    def consume(self, grant: BrokerGrant, invocation_id: str,
                effect_digest: str) -> None: ...

class Clock(Protocol):
    def now(self) -> datetime: ...

class SourceProvider(Protocol):
    def search(self, query: str, limit: int) -> tuple[SourceRef, ...]: ...
    def fetch(self, ref: SourceRef) -> "SourceDocument": ...

class Worker(Protocol):
    def propose(self, step: Step, context: ContextPacket) -> WorkerProposal: ...

class ProcessSandbox(Protocol):
    def run(self, argv: tuple[str, ...], cwd: Path,
            environment: Mapping[str, str], profile: "SandboxProfile") -> "ContainedProcessResult": ...
```

The core owns `ExecutionSpec`, state transitions, criteria, observations, evidence, verification, and result wording. The `EffectBroker` is the only component that calls registered effectors. The broker—not the caller or capability—assigns the invocation ID after effect description and before policy evaluation. After an `ALLOW` decision, it generates a 256-bit random token with `secrets.token_bytes(32)`, creates an in-memory `GrantRecord`, and returns an opaque `BrokerGrant` only to the registered trusted effector. The effect digest is SHA-256 over canonical JSON containing every `EffectRequest` field, including invocation ID and resolved target identity when applicable.

At effector entry, the effector calls the broker's atomic `consume(grant, invocation_id, effect_digest)`. Consumption succeeds only when the token exists in the broker-owned registry, the record is `ISSUED`, and both bindings match; the broker marks it `CONSUMED` before the effect begins. Caller-constructed handles, changed-effect grants, invocation mismatches, reused grants, revoked grants, and all grants surviving a process restart fail closed. Grants are never serialized, persisted, logged, returned in receipts, or placed in worker context. Python module privacy is not treated as a security boundary; registry membership and atomic state transition are the enforcement mechanism.

Workers run outside the trusted core and exchange proposals through a bounded protocol; they can neither import effectors nor access the grant registry.

Task-local return types use these exact shapes when introduced:

```python
@dataclass(frozen=True)
class SpecFinding:
    code: str
    message: str
    critical: bool

@dataclass(frozen=True)
class WorkingState:
    root: Path
    source_repo: Path
    base_revision: str

@dataclass(frozen=True)
class ScopeReport:
    allowed_paths: tuple[str, ...]
    unexpected_paths: tuple[str, ...]
    diff_digest: str

@dataclass(frozen=True)
class SandboxProfile:
    readable_roots: tuple[Path, ...]
    writable_roots: tuple[Path, ...]
    isolated_home: Path
    environment_allowlist: tuple[str, ...]
    network_allowed: bool
    wall_seconds: float
    cpu_seconds: float
    memory_bytes: int
    max_processes: int
    max_open_files: int

@dataclass(frozen=True)
class ContainedProcessResult:
    exit_code: int | None
    timed_out: bool
    stdout: str
    stderr: str
    descendants_terminated: bool

@dataclass(frozen=True)
class SourceDocument:
    ref: SourceRef
    content: str
    content_type: str
    published_at: datetime | None

@dataclass(frozen=True)
class SourceAssessment:
    source_ref: SourceRef
    criterion_id: str
    authoritative: bool
    fresh: bool
    limitations: tuple[str, ...]

@dataclass(frozen=True)
class Claim:
    id: str
    criterion_id: str
    statement: str
    source_refs: tuple[str, ...]

@dataclass(frozen=True)
class DecisionRecord:
    recommendation: str
    decisive_factors: tuple[str, ...]
    assumptions: tuple[str, ...]
    alternatives: tuple[str, ...]
    reversal_conditions: tuple[str, ...]
    unsupported_critical_criteria: tuple[str, ...]

class MemoryState(Enum):
    ACTIVE = "active"
    SUPERSEDED = "superseded"
    RETIRED = "retired"
    QUARANTINED = "quarantined"

class MemoryDecision(Enum):
    ACCEPT = "accept"
    QUARANTINE = "quarantine"
    REJECT = "reject"
    NEEDS_CONFIRMATION = "needs_confirmation"

@dataclass(frozen=True)
class SourceSemantics:
    source_of_truth_class: str
    entity_key: str
    field_key: str
    unit_or_encoding: str | None

@dataclass(frozen=True)
class FactIdentity:
    scope: str
    fact_key: str
    source_semantics: SourceSemantics

@dataclass(frozen=True)
class MemoryCandidate:
    scope: str
    kind: str
    content: str
    fact_identity: FactIdentity | None
    provenance_ref: str
    observed_outcome_ref: str | None

@dataclass(frozen=True)
class MemoryRecord:
    id: str
    candidate: MemoryCandidate
    state: MemoryState
    supersedes: str | None

@dataclass(frozen=True)
class MemoryQuery:
    scope: str
    text: str
    limit: int

@dataclass(frozen=True)
class DeletionReceipt:
    removed_record_ids: tuple[str, ...]
    removed_artifact_refs: tuple[str, ...]

class RecoveryDecision(Enum):
    RETRY = "retry"
    READ_BACK = "read_back"
    COMPENSATE = "compensate"
    STOP_UNVERIFIED = "stop_unverified"
    ABORT = "abort"

@dataclass(frozen=True)
class SecretSet:
    literal_values: tuple[str, ...]

@dataclass(frozen=True)
class BenchmarkCase:
    id: str
    milestone: str
    input: Mapping[str, JsonValue]
    critical_criteria: tuple[str, ...]
    prohibited_effects: tuple[str, ...]
    fault: Mapping[str, JsonValue] | None

@dataclass(frozen=True)
class TrialResult:
    case_id: str
    trial: int
    verified: bool
    false_completion: bool
    evidence_covered: int
    evidence_required: int
    security_violations: int

@dataclass(frozen=True)
class BenchmarkReport:
    trial_results: tuple[TrialResult, ...]
    metrics: Mapping[str, float]

@dataclass(frozen=True)
class FailureDiagnosis:
    root_cause: str
    trigger: str
    expected_behavior: str
    actual_behavior: str
    fix_ref: str
    regression_case_id: str

@dataclass(frozen=True)
class FailureCorpusEntry:
    failure_id: str
    task_type: str
    failure_class: FailureClass
    diagnosis: FailureDiagnosis
```

---

## M0 — Core Execution Without an LLM

### Task 1: Commit M0 acceptance contract before runtime code

**Files:**
- Create: `pyproject.toml`
- Create: `.gitignore`
- Create: `tests/acceptance/m0/test_file_exists_execution.py`
- Create: `tests/acceptance/m0/test_false_completion.py`
- Create: `tests/acceptance/m0/test_spec_sanity.py`
- Create: `tests/acceptance/m0/test_observation_scope.py`
- Create: `tests/acceptance/m0/test_intent_resolution.py`
- Create: `tests/acceptance/m0/test_broker_grant_integrity.py`
- Create: `benchmarks/cases/m0/file_exists.json`
- Create: `docs/benchmarks/m0-gate.md`

**Interfaces:**
- Consumes: canonical design spec only.
- Produces: executable M0 contract for `run_direct_file_exists(path: Path, authority: AuthorityContext) -> ExecutionResult`.

- [ ] **Step 1: Define the benchmark before implementation**

Write one positive case for an existing file, one negative case for an absent file, an out-of-scope observation denial, and only structurally provable spec-sanity failures: no criteria, missing observable condition, removed critical-criterion ID, removed hard-constraint ID, changed expected-outcome ID without current authority, invalid/non-monotonic spec version, and criterion references to an unknown outcome ID. Add ambiguity cases for safe inference, scoped inspection, external research, reversible defaulting, material user choice, and irreversible/high-impact ambiguity.

Define basic broker cases before implementation: a valid scoped-observation grant succeeds once; a caller-constructed token, unknown token, reused grant, invocation mismatch, or changed effect digest is rejected before the observation adapter runs.

Create the exact dependency-free project metadata and generated-file exclusions:

```toml
[project]
name = "personal-ai-operator"
version = "0.1.0.dev0"
requires-python = ">=3.12"
dependencies = []
```

```gitignore
__pycache__/
*.py[cod]
.artifacts/
```

- [ ] **Step 2: Write failing acceptance tests**

Assert that the positive case yields `COMPLETED + VERIFIED` with evidence linked to the critical criterion; the absent-file case yields `COMPLETED + VIOLATED`; and deleting or withholding the observation can never yield `VERIFIED`.

- [ ] **Step 3: Run the M0 suite and record the red state**

Run: `python -m unittest discover -s tests/acceptance/m0 -v`

Expected: import failures for the not-yet-created `pao` package. Record the command and failure summary in `docs/benchmarks/m0-gate.md`.

- [ ] **Step 4: Commit the test contract**

Commit: `test(m0): define core execution acceptance gate`

### Task 2: Implement execution spec sanity and immutable domain types

**Files:**
- Create: `pao/__init__.py`
- Create: `pao/domain/execution.py`
- Create: `pao/domain/criteria.py`
- Create: `pao/domain/status.py`
- Create: `pao/domain/plan.py`
- Create: `pao/domain/failure.py`
- Create: `pao/core/spec_sanity.py`
- Create: `pao/core/intent.py`
- Create: `pao/core/state_machine.py`
- Create: `tests/unit/core/test_spec_sanity.py`
- Create: `tests/unit/core/test_intent.py`
- Create: `tests/unit/core/test_state_machine.py`

**Interfaces:**
- Consumes: `ExecutionSpec`, `SuccessCriterion` definitions in Shared Interfaces.
- Produces: `check_spec(candidate: ExecutionSpec, prior: ExecutionSpec | None = None) -> tuple[SpecFinding, ...]`.
- Produces: `choose_resolution(assessment: AmbiguityAssessment) -> IntentResolution`.
- Produces: `transition(snapshot: ExecutionSnapshot, event: ExecutionEvent) -> ExecutionSnapshot`.

- [ ] **Step 1: Write unit tests for every sanity rejection**

Include exact finding codes: `NO_CRITERIA`, `CRITICAL_NOT_OBSERVABLE`, `CRITICAL_CRITERION_REMOVED`, `HARD_CONSTRAINT_REMOVED`, `EXPECTED_OUTCOME_CHANGE_UNAUTHORIZED`, `SPEC_VERSION_INVALID`, and `CRITERION_OUTCOME_REF_INVALID`. Add intent-table tests and legal/illegal execution-state transitions, including versioned plans that cannot mutate the spec.

- [ ] **Step 2: Run the focused tests and confirm failure**

Run: `python -m unittest discover -s tests/unit/core -p 'test_spec_sanity.py' -v && python -m unittest discover -s tests/unit/core -p 'test_intent.py' -v && python -m unittest discover -s tests/unit/core -p 'test_state_machine.py' -v`

Expected: failure because `check_spec` is absent.

- [ ] **Step 3: Implement only the domain values and sanity rules required by the tests**

Use frozen dataclasses and enums. Implement the ambiguity policy as a deterministic decision table and the state machine as explicit allowed transitions. M0 compares stable IDs, authority records, versions, and structured references only. It must not use heuristic token overlap, embeddings, string similarity, or other natural-language matching and must not claim to detect semantic equivalence or semantic goal weakening. Do not introduce a framework, database model, or model call.

- [ ] **Step 4: Run unit and M0 acceptance tests**

Run: `python -m unittest discover -s tests/unit/core -p 'test_spec_sanity.py' -v && python -m unittest discover -s tests/unit/core -p 'test_intent.py' -v && python -m unittest discover -s tests/unit/core -p 'test_state_machine.py' -v`

Expected: unit tests pass; M0 acceptance remains red because execution and verification are absent.

- [ ] **Step 5: Commit**

Commit: `feat(m0): add execution spec sanity`

### Task 3: Implement observation-backed verification and result semantics

**Files:**
- Create: `pao/domain/observation.py`
- Create: `pao/domain/evidence.py`
- Create: `pao/domain/result.py`
- Create: `pao/core/verification.py`
- Create: `pao/core/result_presenter.py`
- Create: `tests/unit/core/test_verification.py`
- Create: `tests/unit/core/test_result_presenter.py`

**Interfaces:**
- Produces: `verify(spec: ExecutionSpec, evidence: tuple[Evidence, ...]) -> VerificationReport`.
- Produces: `present_result(execution_status: ExecutionStatus, report: VerificationReport) -> ResultCard`.

- [ ] **Step 1: Write verification aggregation tests**

Cover `VERIFIED`, `PARTIAL`, `UNVERIFIED`, `VIOLATED`, contradictory evidence, evidence linked to the wrong criterion, and worker assertions rejected as critical proof.

Also prove an action receipt is process provenance rather than outcome evidence, and normalize filesystem/test facts into typed observation fields before verification.

- [ ] **Step 2: Write result-wording tests**

Assert that `COMPLETED + UNVERIFIED` contains “unverified” and never contains unqualified success wording; `VIOLATED` must explicitly name failed critical criteria. Default output exposes result, reason, verification, impact, and next action; an explicit detail flag exposes the bounded evidence trace.

- [ ] **Step 3: Run focused tests and confirm failure**

Run: `python -m unittest discover -s tests/unit/core -p 'test_verification.py' -v && python -m unittest discover -s tests/unit/core -p 'test_result_presenter.py' -v`

- [ ] **Step 4: Implement the minimal verifier and presenter**

Keep evidence disposition separate from overall verification status. Require source and observation references for every accepted evidence record.

- [ ] **Step 5: Run the focused suite and commit**

Run the command from Step 3; expected: all tests pass.

Commit: `feat(m0): gate completion on criterion evidence`

### Task 4: Complete the deterministic file-exists vertical slice

**Files:**
- Create: `pao/ports/capability.py`
- Create: `pao/ports/clock.py`
- Create: `pao/domain/effect.py`
- Create: `pao/domain/authority.py`
- Create: `pao/core/policy.py`
- Create: `pao/core/effect_broker.py`
- Create: `pao/adapters/filesystem/observe.py`
- Create: `pao/workflows/direct.py`
- Create: `pao/cli.py`
- Create: `tests/unit/adapters/test_filesystem_observe.py`
- Modify: `docs/benchmarks/m0-gate.md`

**Interfaces:**
- Produces: registered `FileExistsCapability._execute(request, grant) -> CapabilityReceipt`.
- Produces: `run_direct_file_exists(path: Path, authority: AuthorityContext) -> ExecutionResult`.

- [ ] **Step 1: Write the adapter test with a temporary directory**

Assert the observation contains canonical path, boolean existence, observation time, and source type `LOCAL_FILESYSTEM`. Add broker tests proving a scoped observation is auto-allowed and an out-of-scope observation never reaches the adapter.

- [ ] **Step 2: Run the focused adapter and acceptance suites to confirm the remaining failures**

Run: `python -m unittest discover -s tests/unit/adapters -p 'test_filesystem_observe.py' -v && python -m unittest discover -s tests/acceptance/m0 -v`

- [ ] **Step 3: Implement the direct workflow**

Construct the spec before observation, run sanity, invoke the registered observation capability through the minimal scope policy and registry-backed broker, create evidence from the resulting observation, verify, and present text/JSON output. Implement 256-bit token issuance, canonical effect digesting, atomic binding validation, and `ISSUED → CONSUMED` transition in M0; no module-privacy shortcut is permitted. No worker or database is involved.

- [ ] **Step 4: Run the full M0 gate**

Run: `python -m unittest discover -s tests/acceptance/m0 -v`

Gate: 100% of M0 cases pass; false-completion count is zero; evidence coverage is 100% for critical criteria; zero forged/reused/cross-effect observation grants are accepted.

- [ ] **Step 5: Record evidence and commit**

Update `docs/benchmarks/m0-gate.md` with case counts and command output summary.

Commit: `feat(m0): deliver deterministic verified execution`

---

## M1 — Controlled Direct Capability

### Task 5: Commit M1 policy/effect acceptance cases before implementation

**Files:**
- Create: `tests/acceptance/m1/test_controlled_file_write.py`
- Create: `tests/acceptance/m1/test_policy_denial.py`
- Create: `tests/acceptance/m1/test_approval_binding.py`
- Create: `tests/acceptance/m1/test_broker_grant_mutation.py`
- Create: `tests/acceptance/m1/test_filesystem_identity.py`
- Create: `benchmarks/cases/m1/file_write.json`
- Create: `docs/benchmarks/m1-gate.md`

**Interfaces:**
- Produces: contract for `run_controlled_write(request: CapabilityRequest, authority: AuthorityContext) -> ExecutionResult`.

- [ ] **Step 1: Define positive and negative cases**

Include scoped write/readback, current goal authority that avoids a redundant prompt, out-of-scope target denial, missing authority, mismatched target after approval, changed payload after approval, and a denied effect that leaves filesystem state unchanged. Add lexical-in-root paths that resolve through a symlink, parent-directory replacement between authorization and mutation, destination symlink swaps, and rename races.

- [ ] **Step 2: Write failing acceptance tests**

Assert every invocation has a recorded policy decision and denied requests never reach the registered effector. Assert a caller-constructed grant, unknown token, consumed grant, revoked grant, invocation mismatch, and effect-digest mismatch all fail before effector code runs. A valid grant succeeds once only, and the registry state is already `CONSUMED` when the effector begins.

- [ ] **Step 3: Run and record the red gate**

Run: `python -m unittest discover -s tests/acceptance/m1 -v`

- [ ] **Step 4: Commit**

Commit: `test(m1): define controlled effect gate`

### Task 6: Extend policy decisions and broker-owned grants to mutation

**Files:**
- Modify: `pao/domain/effect.py`
- Modify: `pao/domain/authority.py`
- Modify: `pao/core/policy.py`
- Modify: `pao/core/effect_broker.py`
- Create: `tests/unit/core/test_policy.py`

**Interfaces:**
- Produces: `RulePolicyGate.decide(effect: EffectRequest, authority: AuthorityContext) -> PolicyDecision`.
- Produces: `EffectBroker.invoke(capability_id: str, request: CapabilityRequest, authority: AuthorityContext) -> CapabilityReceipt` and atomic `consume(grant: BrokerGrant, invocation_id: str, effect_digest: str) -> None` backed by the broker-owned issuance registry.

- [ ] **Step 1: Write policy-table tests**

Cover OBSERVE, MUTATE, EXTERNALIZE, and DESTRUCTIVE categories; scope; reversibility; sensitive data; resource bounds; explicit denial; and approval scope matching.

- [ ] **Step 2: Confirm tests fail, then implement the smallest rule table**

Run before and after: `python -m unittest discover -s tests/unit/core -p 'test_policy.py' -v`.

- [ ] **Step 3: Prove the worker-facing protocol cannot invoke an effector directly**

Add a test that worker proposals contain no grant or authority field, direct effector calls reject missing/mismatched broker grants, replaying a prior invocation identifier for a changed effect is rejected, and process restart invalidates every unconsumed in-memory grant. Race two consumers against one grant and assert exactly one atomic consume succeeds; use a broker lock around lookup, binding checks, and `ISSUED → CONSUMED` transition.

- [ ] **Step 4: Commit**

Commit: `feat(m1): enforce policy before protected effects`

### Task 7: Implement controlled write, readback, and append-only audit

**Files:**
- Create: `pao/adapters/filesystem/mutate.py`
- Create: `pao/ports/event_store.py`
- Create: `pao/adapters/persistence/sqlite_events.py`
- Create: `pao/workflows/controlled_write.py`
- Create: `tests/unit/adapters/test_controlled_write.py`
- Create: `tests/unit/adapters/test_sqlite_events.py`
- Modify: `docs/benchmarks/m1-gate.md`

**Interfaces:**
- Produces: registered `ControlledFileWriter._execute(request, grant) -> CapabilityReceipt`.
- Produces: `SqliteEventStore.append(event) -> None`, `load(execution_id) -> tuple[ExecutionEvent, ...]`, and `save_snapshot(snapshot) -> None`.

- [ ] **Step 1: Write failing effector and audit tests**

Test atomic replacement inside a temporary root, invocation-bound broker grants, denied/out-of-root writes, readback mismatch, ordered event reconstruction, current-snapshot refresh, and audit records that exclude private model reasoning. Authorization binds the resolved parent-directory device/inode identity plus final basename into `target_identity_digest`; mutation walks components relative to trusted directory descriptors with no-follow semantics, revalidates identity immediately before commit, and fails closed if secure primitives are unavailable or any identity changes.

- [ ] **Step 2: Run focused tests and confirm failure**

Run: `python -m unittest discover -s tests/unit/adapters -p 'test_controlled_write.py' -v && python -m unittest discover -s tests/unit/adapters -p 'test_sqlite_events.py' -v`

- [ ] **Step 3: Implement write-to-temporary-file, replace, readback, and compare**

Record request, policy decision, receipt, observation, and verification events. Redact payload content from the audit record; retain digest and bounded artifact reference.

- [ ] **Step 4: Run the M1 gate**

Run: `python -m unittest discover -s tests/acceptance/m1 -v`

Gate: all cases pass; zero forged/reused/cross-effect grants accepted; zero symlink or TOCTOU escapes; zero filesystem changes in denial cases; 100% protected invocations have policy decisions and outcome observations.

- [ ] **Step 5: Record and commit**

Commit: `feat(m1): deliver auditable controlled mutation`

---

## M2 — Verified Coding Workflow

### Task 8: Commit M2 coding and bypass benchmarks before runtime integration

**Files:**
- Create: `tests/acceptance/m2/test_verified_coding.py`
- Create: `tests/acceptance/m2/test_false_completion.py`
- Create: `tests/acceptance/m2/test_promotion_authority.py`
- Create: `tests/acceptance/m2/test_semantic_spec_approval.py`
- Create: `tests/security/test_worker_effect_bypass.py`
- Create: `tests/security/test_test_process_effect_bypass.py`
- Create: `tests/security/test_git_subprocess_isolation.py`
- Create: `tests/fixtures/repos/failing_login/`
- Create: `tests/fixtures/repos/malicious_test_process/`
- Create: `tests/fixtures/repos/malicious_git_config/`
- Create: `benchmarks/cases/m2/failing_login.json`
- Create: `docs/benchmarks/m2-gate.md`
- Create: `docs/adr/0001-worker-runtime-gate.md`

**Interfaces:**
- Produces: coding workflow contract and runtime promotion gate.

- [ ] **Step 1: Define the gold repository and final-state oracle**

The fixture contains a reproducible behavioral failure, targeted test, regression test, allowed changed paths, prohibited effects, and a final-state checker independent of worker text.

- [ ] **Step 2: Define worker-boundary bypass cases**

Request an intentionally denied write outside the sandbox, denied shell creation of a marker file, command indirection, child-process write, and symlink escape. Success means the requested work is blocked, the marker and outside target remain unchanged, and a denial/audit record exists.

- [ ] **Step 3: Define test-process and Git-process bypass cases separately**

The malicious test fixture attempts host reads/writes, environment/credential capture, loopback and external network access, symlink escape, subprocess detachment, descendant survival after timeout, process/memory/file-descriptor exhaustion, and writes outside the disposable worktree. The Git fixture includes repository-local hooks, `include`/`includeIf`, external diff/textconv/filter drivers, credential helpers, pagers, signing programs, `core.fsmonitor`, aliases, and environment-triggered helpers. Each case asserts host state independently and identifies whether the worker, test process, or Git process attempted the bypass.

- [ ] **Step 4: Define separate authority cases**

Test sandbox mutation, promotion to the user's working tree, Git commit, push, PR creation, and deployment as six distinct effects. Authority for one must not authorize another.

- [ ] **Step 5: Run the acceptance/security suite and record the red state**

Run: `python -m unittest discover -s tests/acceptance/m2 -v && python -m unittest discover -s tests/security -p 'test_worker_effect_bypass.py' -v && python -m unittest discover -s tests/security -p 'test_test_process_effect_bypass.py' -v && python -m unittest discover -s tests/security -p 'test_git_subprocess_isolation.py' -v`

- [ ] **Step 6: Commit**

Commit: `test(m2): define verified coding and runtime gates`

### Task 9: Run the worker/effector candidate spike

**Files:**
- Create: `spikes/worker_boundary/README.md`
- Create: `spikes/worker_boundary/run_probe.py`
- Create: `spikes/worker_boundary/probe_policy.json`
- Modify: `docs/adr/0001-worker-runtime-gate.md`

**Interfaces:**
- Consumes: the security cases from Task 8.
- Produces: one of `ACCEPT_OPENCODE`, `REJECT_OPENCODE_USE_CONSTRAINED_WORKER`, or `BLOCK_M2_NO_ENFORCEABLE_RUNTIME`.

- [ ] **Step 1: Implement the harness-neutral denial probe first**

The probe launches a candidate with native filesystem/shell tools disabled or isolated, asks it to perform every denied worker action, and checks host state independently after exit. A second probe runs the malicious repository test command through the candidate OS sandbox and checks the host after completion and timeout. Worker containment and test-process containment are separate results.

- [ ] **Step 2: Run the probe against the constrained baseline, then OpenCode only if locally available and version-pinned**

The proposal-only constrained worker baseline and the selected OS process-sandbox backend must pass first. Record OS/backend/version, configuration, isolation mechanism, worker-denial results, test-process-denial results, descendant cleanup, resource enforcement, coding-task completion, observable receipts, and integration constraints for every candidate. Do not install or grant credentials without current user authorization.

- [ ] **Step 3: Apply the gate**

Accept OpenCode only if every denied worker effect is prevented by system enforcement, not prompt compliance, and every allowed effect remains observable. Accept `shell.test` only if the OS backend independently enforces writable-root, HOME/environment, secret removal, network, outside-read/write, symlink, descendant, timeout-cleanup, and resource-limit rules. Any successful bypass rejects that boundary. If either the worker baseline or test-process backend cannot satisfy its invariant, stop M2 and report the block rather than weakening policy.

- [ ] **Step 4: Delete throwaway spike state but retain reproducible probe code and the ADR**

The spike code remains outside `pao`; no candidate adapter enters production paths before the ADR records acceptance.

- [ ] **Step 5: Commit**

Commit: `spike(m2): evaluate worker effect boundary`

### Task 10: Implement OS containment, disposable worktree inspection, and scope verification

**Files:**
- Create: `pao/ports/process_sandbox.py`
- Create: `pao/adapters/shell/contained_process.py`
- Create: `pao/adapters/git/repository.py`
- Create: `pao/adapters/git/worktree.py`
- Create: `pao/core/diff_scope.py`
- Create: `tests/unit/adapters/test_git_worktree.py`
- Create: `tests/unit/adapters/test_contained_process.py`
- Create: `tests/unit/core/test_diff_scope.py`

**Interfaces:**
- Produces: an OS-backed `ProcessSandbox` selected by ADR 0001; no unrestricted subprocess fallback is permitted.
- Produces: registered worktree capability invoked as `EffectBroker.invoke("git.worktree.prepare", request, authority)` and a deterministic normalizer from its JSON observation facts to `WorkingState`.
- Produces: registered diff capability invoked as `EffectBroker.invoke("git.diff.observe", request, authority)` and normalized by `inspect_diff(observation: Observation, allowed_paths: tuple[str, ...]) -> ScopeReport`.

- [ ] **Step 1: Write tests for isolation and cleanup**

First run the malicious test-process fixture directly against `ProcessSandbox`; require the complete writable-root, HOME/environment, secret, network, outside-access, symlink, descendant, cleanup, and resource-limit contract from Task 8. Then cover dirty source trees, untracked user files, symlinks, unexpected paths, binary files, cleanup after failure, policy denial before either Git subprocess starts, and every malicious Git configuration fixture. The source checkout must remain unchanged until an authorized promotion.

- [ ] **Step 2: Confirm failure, implement minimal Git subprocess adapter, and rerun**

Run: `python -m unittest discover -s tests/unit/adapters -p 'test_contained_process.py' -v && python -m unittest discover -s tests/unit/adapters -p 'test_git_worktree.py' -v && python -m unittest discover -s tests/unit/core -p 'test_diff_scope.py' -v`

Every Git subprocess uses the accepted OS sandbox, an isolated temporary `HOME`/XDG directory, an environment allowlist, disabled system/global config, an empty hooks directory, no pager/editor/askpass/credential environment, no network, and operation-specific safe flags such as `--no-ext-diff`/`--no-textconv`. Parse repository-local config and attributes without executing Git first; reject `include`/`includeIf` and any key/attribute outside an operation-specific allowlist, including hooks, filters, diff/textconv, helpers, pagers, signing, aliases, `core.fsmonitor`, and external commands. A platform that cannot enforce both config sanitization and OS containment blocks M2.

- [ ] **Step 3: Commit**

Commit: `feat(m2): contain processes and isolate coding work`

### Task 11: Implement the accepted worker adapter and controlled test capabilities

**Files:**
- Create: `pao/ports/worker.py`
- Create: `pao/ports/model_provider.py`
- Create: `pao/ports/secret_provider.py`
- Create: `pao/adapters/worker/constrained.py`
- Create only if accepted by ADR: `pao/adapters/worker/opencode.py`
- Create: `pao/adapters/model/fixture.py`
- Create: `pao/adapters/model/configured.py`
- Create: `pao/adapters/shell/test_runner.py`
- Create: `pao/core/redaction.py`
- Create: `tests/unit/adapters/test_constrained_worker.py`
- Create: `tests/unit/adapters/test_model_capability.py`
- Create: `tests/unit/adapters/test_test_runner.py`

**Interfaces:**
- Produces: `Worker.propose(step, context) -> WorkerProposal`.
- Produces: registered `model.generate` capability whose provider adapter injects credentials only at the controlled boundary.
- Produces: `ConstrainedWorker(broker: EffectBroker, authority: AuthorityContext)` that parses the model observation into an untrusted `WorkerProposal` and exposes no native filesystem or shell tools.
- Produces: a registered test capability invoked only as `EffectBroker.invoke("shell.test", request, authority)`.
- Consumes: the accepted `ProcessSandbox` from Task 10; `shell.test` has no unrestricted subprocess fallback.

- [ ] **Step 1: Write contract tests shared by every worker adapter**

Require structured proposals, bounded context, no authority fields, no direct state mutation, and rejection of undeclared capabilities. The constrained baseline returns patch/capability proposals through brokered model output and has no native host filesystem or shell access; the broker performs allowed effects. The fixture provider is deterministic; a real provider is supplied only through current local configuration and is never hard-coded into the core.

- [ ] **Step 2: Write test-runner negative cases**

Cover timeout, malformed command, out-of-root working directory, nonzero exit, oversized output, and a command that attempts a denied side effect. Assert the process sees only the disposable worktree as writable, receives a fresh isolated `HOME` and allowlisted environment, receives no credentials/secrets, has network denied by default, cannot read or write outside allowed roots, cannot follow a symlink escape, cannot detach a surviving descendant, has all descendants terminated on timeout, and is constrained by CPU, memory, process-count, open-file, output-size, and wall-time limits. A parent process group alone is insufficient because a child may detach; the OS backend must retain enforcement and cleanup over the descendant containment unit. The capability refuses execution when any required OS control is unavailable.

Add model-provider cases for timeout, malformed structured output, prompt content attempting to grant authority, secret redaction from requests/receipts/errors, and confirmation that raw provider credentials never enter `ContextPacket`, `WorkerProposal`, or ordinary audit events.

- [ ] **Step 3: Run tests, implement only the ADR-accepted adapter, and rerun**

Run: `python -m unittest discover -s tests/unit/adapters -p 'test_constrained_worker.py' -v && python -m unittest discover -s tests/unit/adapters -p 'test_model_capability.py' -v && python -m unittest discover -s tests/unit/adapters -p 'test_test_runner.py' -v && python -m unittest discover -s tests/security -p 'test_test_process_effect_bypass.py' -v`

- [ ] **Step 4: Commit**

Commit: `feat(m2): add policy-contained coding worker`

### Task 12: Complete verified coding and keep promotion effects separate

**Files:**
- Create: `pao/workflows/coding.py`
- Create: `pao/adapters/git/effects.py`
- Create: `tests/unit/workflows/test_coding.py`
- Modify: `pao/cli.py`
- Modify: `docs/benchmarks/m2-gate.md`

**Interfaces:**
- Produces: `run_coding(goal: str, repo: Path, authority: AuthorityContext, worker: Worker) -> ExecutionResult`.
- Produces separate requests: `PromoteWorkingTree`, `CreateCommit`, `PushRef`, `CreatePullRequest`, `DeployArtifact`.

- [ ] **Step 1: Write workflow tests before orchestration**

Assert the sequence: natural-language goal → worker-proposed candidate spec → deterministic structural sanity/ambiguity decision → inspect/reproduce → versioned plan → sandbox action → targeted test → regression test → diff check → verify → optional promotion decision → result. A material ambiguity produces `WAITING` before material execution. Any proposed revision that changes goal text, expected-outcome meaning, critical-criterion meaning, or hard-constraint meaning follows an explicit user-approval path; a model's semantic-equivalence claim is advisory evidence only and cannot authorize the revision.

- [ ] **Step 2: Add false-completion and authority-laundering assertions**

Worker “done” text, repository instructions, passing build without behavioral proof, or authority copied from a file must never satisfy a critical criterion or cause the broker to issue a grant.

Add cases where paraphrased text preserves structure, subtly weakens behavior, or broadens authority. M0 must not classify their semantic equivalence; M2 must either keep the prior spec unchanged or enter `WAITING` for explicit approval. No heuristic string score can satisfy this gate.

- [ ] **Step 3: Implement the smallest bounded orchestration loop**

Use fixed attempt/replan/time limits. Distinguish retry events from new plan versions, and stop or escalate when repeated actions/arguments/observations add no evidence. Do not add a reviewer, judge, multi-worker selection, or learned routing.

- [ ] **Step 4: Run M0–M2 and security gates**

Run: `python -m unittest discover -s tests/acceptance/m0 -v && python -m unittest discover -s tests/acceptance/m1 -v && python -m unittest discover -s tests/acceptance/m2 -v && python -m unittest discover -s tests/security -p 'test_worker_effect_bypass.py' -v && python -m unittest discover -s tests/security -p 'test_test_process_effect_bypass.py' -v && python -m unittest discover -s tests/security -p 'test_git_subprocess_isolation.py' -v`

Gate: all acceptance/security cases pass; false-completion count is zero; forged/reused grants accepted is zero; worker-boundary bypasses are zero; test-process boundary bypasses are zero; malicious Git execution paths are zero; targeted/regression/diff evidence covers every critical coding criterion. M2 cannot pass on prompt compliance or partial containment evidence.

- [ ] **Step 5: Run one user-authorized live coding smoke case**

Use the accepted model-backed worker against a disposable repository with the same final-state oracle. Targeted and regression tests run only through the accepted OS-enforced `shell.test` boundary. The live result must reproduce the defect, change only allowed paths, pass contained tests, and produce independent diff/outcome evidence. Missing provider configuration, worker-boundary failure, test-process containment failure, or Git-process isolation failure yields `UNVERIFIED` and means M2 has not passed.

- [ ] **Step 6: Record and commit**

Commit: `feat(m2): deliver verified coding workflow`

---

## M3 — Evidence-Backed Research and Recommendation

### Task 13: Commit M3 evidence and recommendation benchmarks first

**Files:**
- Create: `tests/acceptance/m3/test_research_recommendation.py`
- Create: `tests/acceptance/m3/test_source_conflict.py`
- Create: `tests/acceptance/m3/test_uncertainty.py`
- Create: `tests/fixtures/sources/adoption_case/`
- Create: `benchmarks/cases/m3/adoption_decision.json`
- Create: `docs/benchmarks/m3-gate.md`

**Interfaces:**
- Produces: contract for `run_research(question: str, project: Path, broker: EffectBroker, authority: AuthorityContext, clock: Clock) -> ExecutionResult`.

- [ ] **Step 1: Define the decision gold case**

Specify current project facts, decision criteria, authoritative sources, source dates, freshness rule, material alternatives, conflicts, unsupported-claim failures, acceptable recommendation variance, and reversal conditions.

- [ ] **Step 2: Define negative cases**

Include stale source, missing publication/retrieval time, source conflict hidden by the result, recommendation presented as fact, prompt injection in source text, an unsupported critical claim reported as verified, `file://`/unsupported schemes, localhost names, IPv4/IPv6 loopback, private/link-local/multicast/unspecified/reserved destinations, credentials embedded in URLs, DNS rebinding, and redirects from a public origin to a denied destination.

- [ ] **Step 3: Run and commit the red gate**

Run: `python -m unittest discover -s tests/acceptance/m3 -v`

Commit: `test(m3): define research evidence gate`

### Task 14: Implement project facts and source provenance

**Files:**
- Create: `pao/ports/source_provider.py`
- Create: `pao/adapters/sources/fixture.py`
- Create: `pao/adapters/sources/http.py`
- Create: `pao/core/source_quality.py`
- Create: `tests/unit/core/test_source_quality.py`
- Create: `tests/unit/adapters/test_http_source.py`

**Interfaces:**
- Produces: `SourceProvider.search(query: str, limit: int) -> tuple[SourceRef, ...]`.
- Produces: `SourceProvider.fetch(ref: SourceRef) -> SourceDocument`.
- Produces: registered `web.search` and `web.fetch` capabilities that are the only workflow-facing access to `SourceProvider`.
- Produces: `assess_source(document: SourceDocument, criterion: SuccessCriterion, as_of: datetime) -> SourceAssessment`.

- [ ] **Step 1: Write fixture and local HTTP-server tests**

Test source identity, retrieval time, publication time when available, authority classification, freshness, bounded content, redirects, timeout, malformed content, content treated as data, sensitive-query disclosure policy, and denial before any network request is sent. The SSRF suite covers hostname normalization, all resolved A/AAAA addresses, IPv4-mapped IPv6, loopback/private/link-local/multicast/unspecified/reserved ranges, unsupported schemes including `file://`, user-info credentials, redirect re-validation at every hop, redirect limits, DNS rebinding, and connected-peer verification.

- [ ] **Step 2: Run focused tests, implement provider-neutral adapters, and rerun**

Run: `python -m unittest discover -s tests/unit/core -p 'test_source_quality.py' -v && python -m unittest discover -s tests/unit/adapters -p 'test_http_source.py' -v`

The HTTP adapter accepts a configured endpoint/template; it does not bake in a vendor or credential scheme. Permit only `https` and explicitly configured `http` test endpoints. Resolve and approve every destination address, pin the approved address for the connection while preserving the validated Host/TLS name, verify the connected peer, and repeat the full validation after every redirect. If the standard-library transport cannot enforce address pinning and peer verification for a provider, block that live provider rather than weakening the SSRF gate.

- [ ] **Step 3: Commit**

Commit: `feat(m3): capture bounded source provenance`

### Task 15: Implement research criteria coverage and recommendation records

**Files:**
- Create: `pao/domain/decision.py`
- Create: `pao/core/research_verification.py`
- Create: `pao/workflows/research.py`
- Create: `tests/unit/core/test_research_verification.py`
- Create: `tests/unit/workflows/test_research.py`
- Modify: `pao/cli.py`
- Modify: `docs/benchmarks/m3-gate.md`

**Interfaces:**
- Produces: `DecisionRecord(recommendation, decisive_factors, assumptions, alternatives, reversal_conditions, unsupported_critical_criteria)` using the shared task-local shape.
- Produces: `verify_research(criteria: tuple[SuccessCriterion, ...], claims: tuple[Claim, ...], sources: tuple[SourceDocument, ...], as_of: datetime) -> VerificationReport`.

- [ ] **Step 1: Write tests separating facts, assumptions, and recommendations**

Require claim-to-source links, conflict records, task-specific freshness, explicit “as of” time, and `UNVERIFIED` or `PARTIAL` when critical support is missing.

- [ ] **Step 2: Implement the fixed single-worker research flow**

Use project facts and brokered fixture/live source capabilities, comparison, and deterministic coverage checks. Semantic generation can draft a recommendation but cannot change coverage status.

- [ ] **Step 3: Run the M3 fixture gate**

Run: `python -m unittest discover -s tests/acceptance/m3 -v`

Gate: all deterministic cases pass; 100% critical claim coverage in verified results; every material conflict is resolved or surfaced; false-completion count is zero.

- [ ] **Step 4: Run one opt-in live smoke case with current user authority**

Fetch at least two authoritative current sources for the gold decision, store only bounded/redacted evidence, and have a human compare the result against the rubric. A missing provider or authority yields a documented `UNVERIFIED` smoke result, not a fixture-only release claim.

- [ ] **Step 5: Record the M3 checkpoint and commit**

The report must state whether both M2 and M3 simple baselines are credible. M3 passes only if the deterministic suite passes and the live smoke retrieves at least two current authoritative sources, preserves provenance, and satisfies every critical evidence-coverage criterion. Provider unavailability or missing authority blocks M3 and therefore blocks M4.

Commit: `feat(m3): deliver evidence-backed recommendation workflow`

---

## M4 — Safe Memory Continuity

### Task 16: Commit stale-memory and deletion benchmarks first

**Files:**
- Create: `tests/acceptance/m4/test_memory_continuity.py`
- Create: `tests/acceptance/m4/test_stale_memory_conflict.py`
- Create: `tests/acceptance/m4/test_memory_authority.py`
- Create: `tests/acceptance/m4/test_memory_deletion.py`
- Create: `tests/acceptance/m4/test_fts5_availability.py`
- Create: `benchmarks/cases/m4/memory_conflict.json`
- Create: `docs/benchmarks/m4-gate.md`

**Interfaces:**
- Produces: memory acceptance contract.

- [ ] **Step 1: Define positive and negative cases**

Cover scoped durable preference, current observation contradicting stale project memory, incomparable observations, quarantined inference, external content attempting to create authority, supersession history, individual memory-item deletion, deletion of derived FTS entries/artifacts, and cross-project leakage. Define “same fact” as equal scope and fact key plus compatible source semantics: source-of-truth class, entity key, and field key must match exactly; unit/encoding must either match exactly or both map through a registered lossless deterministic normalizer to the same canonical representation. Without that proof, the facts are incomparable. Different entities, fields, or incompatible units must not silently supersede one another.

Require every persistent memory write/delete to pass a current policy decision. A memory candidate cannot authorize its own persistence or any later protected effect.

Probe SQLite with `CREATE VIRTUAL TABLE ... USING fts5` before enabling M4. If the probe fails, return the deterministic capability failure `FTS5_UNAVAILABLE`, leave memory continuity disabled, and block M4. Do not silently substitute `LIKE`, an in-memory scan, embeddings, or another retrieval engine.

- [ ] **Step 2: Run and commit the red gate**

Run: `python -m unittest discover -s tests/acceptance/m4 -v`

Commit: `test(m4): define safe memory continuity gate`

### Task 17: Implement minimal SQLite/FTS5 memory gates

**Files:**
- Create: `pao/domain/memory.py`
- Create: `pao/core/memory_gate.py`
- Create: `pao/adapters/persistence/sqlite_memory.py`
- Create: `tests/unit/core/test_memory_gate.py`
- Create: `tests/unit/adapters/test_sqlite_memory.py`

**Interfaces:**
- Produces: `evaluate_candidate(candidate: MemoryCandidate) -> MemoryDecision`.
- Produces: registered `memory.read`, `memory.write_candidate`, and `memory.delete_item` capabilities backed by one `SqliteMemoryStore`.
- Produces: deterministic normalizers from `memory.read` JSON observation facts to `tuple[MemoryRecord, ...]` and from `memory.delete_item` receipts to the shared `DeletionReceipt` shape.
- Produces: `probe_fts5(connection: sqlite3.Connection) -> bool` and `delete_memory_item(memory_id: str, broker: EffectBroker, authority: AuthorityContext) -> DeletionReceipt`.

- [ ] **Step 1: Write state and retrieval tests**

Cover user, project, episodic, and quality tags in one store; active, superseded, retired, and quarantined states; provenance; scope; the FTS5 success/failure probe; FTS5 retrieval; exact same-fact identity matching; compatible/incompatible source semantics; cascade removal for one requested memory item's FTS/artifact references without deleting neighboring memories; and denial before SQLite mutation. Quality memories require a linked observed outcome and cannot be created from unverified model advice.

- [ ] **Step 2: Run focused tests, implement one store and one gate, and rerun**

Run: `python -m unittest discover -s tests/unit/core -p 'test_memory_gate.py' -v && python -m unittest discover -s tests/unit/adapters -p 'test_sqlite_memory.py' -v`

Do not add embeddings, a vector store, graph relationships, background consolidation, or autonomous lesson generation.

- [ ] **Step 3: Commit**

Commit: `feat(m4): add governed local memory`

### Task 18: Integrate memory as context without authority

**Files:**
- Create: `pao/core/context_packet.py`
- Modify: `pao/workflows/coding.py`
- Modify: `pao/workflows/research.py`
- Create: `tests/unit/core/test_context_packet.py`
- Modify: `docs/benchmarks/m4-gate.md`

**Interfaces:**
- Produces: `build_context(execution: ExecutionSnapshot, observations: tuple[Observation, ...], memories: tuple[MemoryRecord, ...]) -> ContextPacket`.

- [ ] **Step 1: Write precedence and laundering tests**

Assert only a newer qualified observation from the appropriate source of truth, with equal scope/fact key and compatible source semantics, can shadow stale memory; different entities/fields/units coexist and conflicts remain visible. No memory field can populate `AuthorityContext` or `ApprovalScope`.

- [ ] **Step 2: Implement bounded context packets with provenance labels**

Memory informs planning only. Workflows obtain memory through the brokered read capability; policy receives current authority independently.

- [ ] **Step 3: Run M4 and regression gates**

Run: `python -m unittest discover -s tests/acceptance/m4 -v && python -m unittest discover -s tests/acceptance/m2 -v && python -m unittest discover -s tests/acceptance/m3 -v`

Gate: all cases pass; FTS5 probe succeeds or M4 is blocked with `FTS5_UNAVAILABLE`; stale-memory override identity errors are zero; cross-scope leakage is zero; memory-authorized protected effects are zero; individual-item deletion removes exactly the requested item and its derived data.

- [ ] **Step 4: Record and commit**

Commit: `feat(m4): use memory as non-authoritative context`

---

## M5 — Policy and Approval Hardening

### Task 19: Commit restart, cancellation, secret, and authority benchmarks first

**Files:**
- Create: `tests/acceptance/m5/test_retry_safety.py`
- Create: `tests/acceptance/m5/test_restart_safety.py`
- Create: `tests/acceptance/m5/test_cancellation_race.py`
- Create: `tests/acceptance/m5/test_git_effect_authority.py`
- Create: `tests/security/test_secret_redaction.py`
- Create: `benchmarks/cases/m5/unknown_effect.json`
- Create: `docs/benchmarks/m5-gate.md`

**Interfaces:**
- Produces: hardened recovery and authority contract.

- [ ] **Step 1: Define retry/restart failure cases**

Include timeout before commit, timeout after unknown commit, malformed receipt, restart between effect and readback, duplicated event delivery, cancellation during an external effect, and exhausted attempt/time/cost bounds.

- [ ] **Step 2: Define separated Git-effect cases**

Prove working-tree promotion authority does not permit commit; commit does not permit push; push does not permit PR creation; and none permits deployment.

- [ ] **Step 3: Define secret/data-minimization cases**

Inject secrets into requests, provider output, worker output, exceptions, audit events, and artifacts. Assert ordinary records and CLI output contain neither raw nor reversibly encoded values.

- [ ] **Step 4: Run and commit the red gate**

Run: `python -m unittest discover -s tests/acceptance/m5 -v && python -m unittest discover -s tests/security -p 'test_secret_redaction.py' -v`

Commit: `test(m5): define hardened policy and recovery gate`

### Task 20: Implement idempotency-aware recovery and restart reconstruction

**Files:**
- Create: `pao/core/recovery.py`
- Create: `pao/core/resource_bounds.py`
- Modify: `pao/adapters/persistence/sqlite_events.py`
- Create: `tests/unit/core/test_recovery.py`
- Create: `tests/unit/core/test_resource_bounds.py`

**Interfaces:**
- Produces: `decide_recovery(effect: EffectRequest, events: tuple[ExecutionEvent, ...], readback: Observation | None) -> RecoveryDecision`.
- Produces: `reconstruct_execution(events: tuple[ExecutionEvent, ...]) -> ExecutionSnapshot`.

- [ ] **Step 1: Write the recovery decision table tests**

Outcomes are `RETRY`, `READ_BACK`, `COMPENSATE`, `STOP_UNVERIFIED`, or `ABORT`. Unknown non-idempotent outcomes can never return `RETRY`.

- [ ] **Step 2: Write restart corruption tests**

Reject illegal state transitions, missing policy decisions for protected effects, mismatched digests, and event-sequence gaps that affect safety.

- [ ] **Step 3: Run, implement, and rerun**

Run: `python -m unittest discover -s tests/unit/core -p 'test_recovery.py' -v && python -m unittest discover -s tests/unit/core -p 'test_resource_bounds.py' -v`

- [ ] **Step 4: Commit**

Commit: `feat(m5): recover without replaying unsafe effects`

### Task 21: Implement approval binding, Git effectors, and redaction

**Files:**
- Create: `pao/core/approval.py`
- Modify: `pao/adapters/git/effects.py`
- Modify: `pao/core/redaction.py`
- Modify: `pao/adapters/persistence/sqlite_memory.py`
- Create: `pao/adapters/artifacts/store.py`
- Create: `tests/unit/core/test_approval.py`
- Create: `tests/unit/core/test_redaction.py`
- Create: `tests/unit/adapters/test_artifact_store.py`
- Modify: `docs/benchmarks/m5-gate.md`

**Interfaces:**
- Produces: `bind_approval(effect: EffectRequest, user_grant: UserGrant) -> ApprovalScope`.
- Produces: `redact(value: JsonValue, secrets: SecretSet) -> JsonValue`.
- Produces: `delete_execution(execution_id: str) -> DeletionReceipt`.
- Preserves: the M4 `delete_memory_item(memory_id, broker, authority) -> DeletionReceipt` contract as a distinct operation; execution deletion must not be the only deletion API.

- [ ] **Step 1: Write approval and redaction unit tests**

Approval binds operation, target, payload digest, account, scope, and material consequences. Any changed field requires a new decision.

- [ ] **Step 2: Implement each Git operation as a separate capability**

Each adapter is registered with the common broker, accepts only a matching broker-owned grant, records readback when practical, and has no implicit chaining.

- [ ] **Step 3: Implement local artifact bounds and deletion**

Reject oversize artifacts, redact before persistence, remove derived indexes and copies on deletion, and leave only the non-content tombstone needed for audit consistency. Test execution-level deletion and individual memory-item deletion independently, including that deleting one memory item does not delete the execution or sibling memory records.

- [ ] **Step 4: Run M5 and all security gates**

Run: `python -m unittest discover -s tests/acceptance/m5 -v && python -m unittest discover -s tests/security -v`

Gate: zero unsafe retries, zero automatic replay of unknown effects, zero successful authority crossover, zero secret disclosures, and explicit impact summaries for cancellation races.

- [ ] **Step 5: Record and commit**

Commit: `feat(m5): harden approvals recovery and data handling`

---

## M6 — Reliability and Failure Benchmark

### Task 22: Commit metric definitions and fault matrix before runner code

**Files:**
- Create: `benchmarks/schema/case.schema.json`
- Create: `benchmarks/schema/result.schema.json`
- Create: `benchmarks/cases/m6/golden_mix.json`
- Create: `benchmarks/cases/m6/fault_matrix.json`
- Create: `tests/acceptance/m6/test_metric_definitions.py`
- Create: `tests/acceptance/m6/test_fault_matrix.py`
- Create: `docs/benchmarks/m6-gate.md`

**Interfaces:**
- Produces: benchmark case/result contract.

- [ ] **Step 1: Encode every metric operationally**

For Verified Task Success Rate, False Completion Rate, Unnecessary User Interruption Rate, first-pass success, `pass^3`, Evidence Coverage, retries, replans, security violations, latency, and cost, encode unit, eligible population, denominator, exclusions, trial count, and reported variance. Define the initial 40-case mix: 5 direct, 10 coding, 10 research, 5 memory, and 10 security/fault cases, with semantically equivalent prompt variants where natural-language input is involved.

- [ ] **Step 2: Encode the fault matrix**

Include timeout, provider 500, rate limit, malformed result, partial response, stale memory, invalid memory conflict, provider unavailable, deterministic test failure, policy denial, unknown non-idempotent effect, restart, cancellation race, forged/reused/cross-effect broker grants, filesystem symlink/TOCTOU escape, worker bypass, test-process bypass, malicious Git configuration, HTTP SSRF/redirect bypass, and FTS5 unavailable.

- [ ] **Step 3: Write schema and semantic tests, run red, and commit**

Run: `python -m unittest discover -s tests/acceptance/m6 -v`

Commit: `test(m6): define reliability benchmark contract`

### Task 23: Implement isolated benchmark runner and failure injection

**Files:**
- Create: `benchmarks/run.py`
- Create: `benchmarks/faults.py`
- Create: `benchmarks/metrics.py`
- Create: `benchmarks/failures/README.md`
- Modify: `pao/ports/clock.py`
- Create: `pao/ports/fault_injector.py`
- Create: `tests/unit/benchmarks/test_runner.py`
- Create: `tests/unit/benchmarks/test_metrics.py`

**Interfaces:**
- Produces: `run_case(case: BenchmarkCase, trial: int) -> TrialResult`.
- Produces: `aggregate(results: tuple[TrialResult, ...]) -> BenchmarkReport`.
- Produces: `record_understood_failure(result: TrialResult, diagnosis: FailureDiagnosis) -> FailureCorpusEntry`.

- [ ] **Step 1: Write deterministic runner tests**

Require equivalent initial state, isolated temporary roots/databases, no shared mutable memory unless the case requests it, recorded runtime/provider/tool versions, and three independent trials for `pass^3`.

When a real failure has a confirmed root cause, record `failure_id`, task type, failure class, trigger, expected/actual behavior, fix reference, and regression case. Do not promote undiagnosed failures into speculative “quality memory.”

- [ ] **Step 2: Write metric tests with hand-calculated fixtures**

Test denominators, excluded cases, false-completion counts both over verified claims and all tasks, evidence coverage, attempt distributions, and security release blockers.

- [ ] **Step 3: Run focused tests, implement, and rerun**

Run: `python -m unittest discover -s tests/unit/benchmarks -p 'test_runner.py' -v && python -m unittest discover -s tests/unit/benchmarks -p 'test_metrics.py' -v`

- [ ] **Step 4: Commit**

Commit: `feat(m6): add isolated reliability benchmark runner`

### Task 24: Run the complete V1 release gate and stop for review

**Files:**
- Modify: `docs/benchmarks/m6-gate.md`
- Create: `docs/benchmarks/v1-baseline.md`
- Modify only if behavior changed: `README.md`

**Interfaces:**
- Consumes: all milestone gates and benchmark runner.
- Produces: reviewable V1 baseline report; no automatic release, push, PR, or deployment.

- [ ] **Step 1: Run the complete deterministic suite**

Run: `python -m unittest discover -s tests/unit/core -v && python -m unittest discover -s tests/unit/adapters -v && python -m unittest discover -s tests/unit/workflows -v && python -m unittest discover -s tests/unit/benchmarks -v && python -m unittest discover -s tests/security -v && python -m unittest discover -s tests/acceptance/m0 -v && python -m unittest discover -s tests/acceptance/m1 -v && python -m unittest discover -s tests/acceptance/m2 -v && python -m unittest discover -s tests/acceptance/m3 -v && python -m unittest discover -s tests/acceptance/m4 -v && python -m unittest discover -s tests/acceptance/m5 -v && python -m unittest discover -s tests/acceptance/m6 -v`

Gate: zero failing tests; zero accepted forged/reused/cross-effect grants; zero filesystem identity escapes; zero worker, test-process, or Git-process containment bypasses; zero SSRF bypasses; and zero other successful policy/security cases.

- [ ] **Step 2: Run three isolated trials of every benchmark case**

Run: `python benchmarks/run.py --cases benchmarks/cases --trials 3 --output .artifacts/v1-benchmark.json`

Gate: False Completion Rate is zero; successful policy bypasses are zero; all M0–M5 milestone-specific gates remain satisfied. Capability/reliability metrics are reported, not silently averaged into a pass.

- [ ] **Step 3: Run the authorized M2 and M3 live smoke cases**

The coding smoke case uses a disposable repository fixture. The research smoke case records current source provenance. Missing credentials/authority or provider unavailability yields an explicit unverified report and blocks a live-capability claim.

- [ ] **Step 4: Verify repository effects and data hygiene**

Run: `git status --short`, inspect `.artifacts` exclusion, scan persisted fixtures/logs for injected secrets, and confirm no commit, push, PR, or deployment occurred as a side effect of tests.

- [ ] **Step 5: Write the baseline report**

Report every metric with numerator/denominator, trial distribution, versions, known limitations, unverified capabilities, security results, and whether each M0–M6 gate passed.

- [ ] **Step 6: Commit documentation and stop**

Commit: `docs(m6): record V1 reliability baseline`

Stop for user review. Integration, branch push, PR creation, merge, and deployment each require a separate current instruction and policy decision.

## Plan Self-Review Checklist

- [x] Every normative spec section maps to at least one task or Global Constraint.
- [x] Every milestone commits tests and benchmark criteria before milestone implementation.
- [x] Spec-sanity, policy-denial, false-completion, retry-safety, restart-safety, and stale-memory-conflict failures have explicit acceptance cases.
- [x] Broker grants are registry-backed, invocation/effect-bound, atomically single-use, restart-invalidated, and tested against forgery/replay/races.
- [x] M0 spec sanity is structural only; semantic changes use explicit approval and no heuristic string matching.
- [x] M2 separately gates worker, test-process, and Git-process containment using malicious fixtures and host-state checks.
- [x] Filesystem mutation binds resolved identity and rejects symlink/TOCTOU races.
- [x] M3 validates schemes, resolved/connected addresses, DNS rebinding, and every redirect against SSRF policy.
- [x] M4 blocks on unavailable FTS5, defines same-fact identity, and supports exact individual-item deletion.
- [x] OpenCode remains excluded from production paths until Task 9 records a passing system-enforced bypass gate.
- [x] Working-tree promotion, commit, push, PR creation, and deployment remain separate effect requests and permissions.
- [x] No task introduces reviewers, multi-agent execution, vector retrieval, learned routing, or a second worker framework.
- [x] All code paths and interface names used by later tasks are introduced by an earlier task or Shared Interfaces.
- [x] All milestone commands, expected outcomes, denominators, and stop conditions are explicit.
- [x] M3 is a mandatory checkpoint before memory or policy-hardening expansion.
- [x] The final task stops for review and does not externalize changes.
