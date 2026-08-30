# Personal AI Operator V1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Deliver the approved M0–M6 Verified Execution Core as a sequence of independently testable vertical slices, ending in verified coding and evidence-backed research workflows without weakening policy or evidence invariants.

**Architecture:** Use a small Python package with an execution-centric domain core, ports for capabilities/workers/persistence, and standard-library adapters. Each milestone begins by committing executable acceptance cases and failure cases, then adds only enough implementation to pass that milestone; advanced components stay excluded unless benchmark evidence promotes them.

**Tech Stack:** Python 3.12, Python standard library, `unittest`, SQLite with FTS5, filesystem artifacts, JSON/JSONL fixtures, and a CLI text/JSON result surface. External model, search, and coding-harness providers remain replaceable adapters selected by explicit milestone gates.

**Spec:** `docs/superpowers/specs/2026-08-27-personal-ai-operator-design.md`

## Global Constraints

- Preserve the core loop: `Understand → Define → Decide → Act → Observe → Prove → Result`.
- No critical evidence, no `VERIFIED` completion.
- Required/default V1 paths incur zero paid API or service monetary cost. They require
  no credit purchase or paid-billing enablement, perform no automatic paid fallback or
  billing upgrade, and deny unknown monetary eligibility before invocation. Generic
  resource units remain separate from monetary eligibility.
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
5. **Fixture-first providers with separately authorized live smoke cases:** deterministic fixtures establish repeatable development gates but never substitute for required live evidence. Any provider on a required path must independently prove zero paid monetary cost and fail conservatively when unavailable or exhausted; no automatic provider fallback or billing upgrade is permitted.

## Validation-First Hardening Schedule

The early milestones deliberately prove the narrowest useful Operator. They do not claim that arbitrary hostile in-process code, repositories, or network destinations are safe. M5 hardens those boundaries after the coding and research baselines are credible, and M6 retains every hardened case as release regression coverage.

| Mechanism deferred from its first-use milestone | Baseline retained before M5 | Hardened M5 contract | Why the earlier invariant still holds |
|---|---|---|---|
| Broker-grant forgery, replay, race, and restart resistance (M0/M1 → M5) | The trusted broker owns the capability registry, records policy before invocation, and is the only public effect path; worker messages contain proposals only. | Opaque broker-owned issuance registry, invocation/effect binding, atomic single use, restart invalidation, and adversarial tests. | Early effectors remain unreachable from the out-of-process worker, and every exercised protected effect still passes the broker and policy gate. M5 adds defense in depth against hostile in-process callers and concurrency/recovery faults. |
| Filesystem identity and exhaustive symlink/TOCTOU races (M1 → M5) | Canonical root checks, rejection of symlink path components, mutation in a disposable/scoped root, atomic replace, and readback. | Resolved filesystem identity binding, descriptor-relative/no-follow operations, identity revalidation, and race fixtures. | M1 proves controlled mutation for cooperative inputs inside an explicit root without claiming adversarial race safety. Denial, scope, policy, and outcome-observation invariants remain enforced. |
| Hostile test-process containment and descendant/resource escape matrix (M2 → M5) | Disposable worktree, isolated HOME, sanitized allowlisted environment, credential removal, bounded execution/output, process-group timeout cleanup, and no promotion by default. | Stronger OS containment for reads/writes, network, symlinks, descendants, and resource limits, with malicious-process fixtures. | M2 proves a bounded coding slice on known fixtures. The worker still cannot directly execute protected effects, and test receipts never substitute for independent outcome evidence. |
| Exhaustive malicious Git configuration matrix (M2 → M5) | Fixed Git argv, isolated HOME/global configuration, disabled hooks/pagers/editors/askpass, credential removal, no remote operation, and disposable worktree. | Repository-local include/filter/textconv/helper/signing/fsmonitor/alias fixtures plus OS containment. | M2 Git use is local, bounded, non-promoting, and sanitized; commit, push, PR, and deployment remain separate and unavailable without distinct authority. |
| General SSRF, DNS-rebinding, address-pinning, and redirect hardening (M3 → M5) | One approved provider adapter owns its endpoint and accepts only opaque provider-issued references; workflows cannot supply arbitrary URLs. | Scheme/address/peer validation, redirect revalidation, DNS-rebinding defenses, and provider transport bypass fixtures where network transport permits redirects or dynamic destinations. | M3 exposes no arbitrary URL-fetch capability. Provenance, freshness, conflict disclosure, evidence coverage, and current-source precedence remain mandatory. |

Deferral narrows each milestone's supported threat model; it does not weaken completion wording or authority. Any input outside an early baseline is rejected or reported unsupported/`UNVERIFIED`, never treated as verified success.

## Planned File Map

```text
pyproject.toml                              package metadata; Python >=3.12; no runtime dependencies
pao/domain/                            immutable execution, criterion, effect, evidence, and result types
pao/core/                              spec sanity, orchestration, verification, policy, recovery
pao/ports/                             capability, worker, clock, persistence, and source protocols
pao/adapters/                          filesystem, shell, approved-source, model, SQLite, artifact, and worker adapters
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

class EvidenceKind(Enum):
    DETERMINISTIC_CHECK = "deterministic_check"
    DIRECT_OBSERVATION = "direct_observation"
    AUTHORITATIVE_SOURCE = "authoritative_source"
    SEMANTIC_REVIEW = "semantic_review"
    PROCESS_PROVENANCE = "process_provenance"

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
    account: str | None = None
    consequences_digest: str = ""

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
    source_ref: str
    kind: EvidenceKind
    observable_condition: ObservableCondition | None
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
class ProjectPolicy:
    denied_operations: tuple[str, ...] = ()
    filesystem_roots: tuple[str, ...] = ()
    max_resource_units: float | None = None
    deny_sensitive_data: bool = False

@dataclass(frozen=True)
class AuthorityContext:
    execution_id: str
    current_user_grants: tuple["UserGrant", ...]
    project_policy_refs: tuple[str, ...]
    project_policy: ProjectPolicy | None = None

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
    evidence_trace: tuple[str, ...] = ()

class Capability(Protocol):
    def describe_effect(self, request: CapabilityRequest) -> EffectDescription: ...
    def _execute(self, request: CapabilityRequest) -> CapabilityReceipt: ...

class PolicyGate(Protocol):
    def decide(self, effect: EffectRequest, authority: AuthorityContext) -> PolicyDecision: ...

class EffectBroker(Protocol):
    def invoke(self, capability_id: str, request: CapabilityRequest,
               authority: AuthorityContext) -> CapabilityReceipt: ...

class Clock(Protocol):
    def now(self) -> datetime: ...

class SourceProvider(Protocol):
    def search(self, query: str, limit: int) -> tuple[SourceRef, ...]: ...
    def fetch(self, ref: SourceRef) -> "SourceDocument": ...

class Worker(Protocol):
    def propose(self, step: Step, context: ContextPacket) -> WorkerProposal: ...

class BoundedProcessRunner(Protocol):
    def run(self, argv: tuple[str, ...], cwd: Path,
            environment: Mapping[str, str], limits: "ProcessLimits") -> "BoundedProcessResult": ...
```

The core owns `ExecutionSpec`, state transitions, criteria, observations, evidence, verification, and result wording. Through M4, the `EffectBroker` owns the registered capability instances and is the only public component that calls them. It assigns the invocation ID, obtains and records policy, and calls the selected adapter only after `ALLOW`. Capability instances are never serialized or exposed through the worker protocol. This is an architectural boundary between the trusted core and an out-of-process proposal-only worker, not a claim that Python module privacy prevents a hostile in-process caller.

M5 upgrades this baseline to an opaque broker-owned issuance registry: a grant is bound to the broker-assigned invocation ID and exact canonical effect digest, consumed atomically once, and invalid after restart. Forgery, replay, cross-effect use, races, and restart cases become M5 acceptance requirements before the hardened V1 release and before Git externalization effectors are enabled. Grants are never placed in worker context, persisted, logged, or returned in receipts.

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
class ProcessLimits:
    isolated_home: Path
    environment_allowlist: tuple[str, ...]
    wall_seconds: float
    max_output_bytes: int

@dataclass(frozen=True)
class BoundedProcessResult:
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
class FactIdentity:
    scope: str
    namespace: str
    key: str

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
- Create: `tests/acceptance/m0/test_policy_broker.py`
- Create: `benchmarks/cases/m0/file_exists.json`
- Create: `docs/benchmarks/m0-gate.md`

**Interfaces:**
- Consumes: canonical design spec only.
- Produces: executable M0 contract for `run_direct_file_exists(path: Path, authority: AuthorityContext) -> ExecutionResult`.

- [ ] **Step 1: Define the benchmark before implementation**

Write one positive case for an existing file, one negative case for an absent file, an out-of-scope observation denial, and only structurally provable spec-sanity failures: no criteria, missing observable condition, removed critical-criterion ID, removed or changed exact immutable hard-constraint value, changed expected-outcome ID, invalid/non-monotonic spec version, and criterion references to an unknown outcome ID. Add ambiguity cases for safe inference, scoped inspection, external research, reversible defaulting, material user choice, and irreversible/high-impact ambiguity. Structural findings report changes only; orchestration/policy decides whether current authority covers a change or explicit approval is required.

Define basic broker cases before implementation: a recording `PolicyGate` proves every scoped observation is evaluated before adapter invocation, an allowed request reaches only the broker-registered adapter, a denied request does not reach it, and the public worker/request surface exposes neither adapter instances nor an invocation shortcut. Do not add a production broker query API solely for test observation; later audit/event persistence provides durable policy provenance.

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

Run: `python3 -m unittest discover -s tests/acceptance/m0 -v`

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

Include exact finding codes: `NO_CRITERIA`, `CRITICAL_NOT_OBSERVABLE`, `CRITICAL_CRITERION_REMOVED`, `HARD_CONSTRAINT_REMOVED`, `EXPECTED_OUTCOME_CHANGED`, `SPEC_VERSION_INVALID`, and `CRITERION_OUTCOME_REF_INVALID`. Add intent-table tests and legal/illegal execution-state transitions, including versioned plans that cannot mutate the spec. `check_spec` reports structural changes and does not decide whether they are authorized.

- [ ] **Step 2: Run the focused tests and confirm failure**

Run: `python3 -m unittest discover -s tests/unit/core -p 'test_spec_sanity.py' -v && python3 -m unittest discover -s tests/unit/core -p 'test_intent.py' -v && python3 -m unittest discover -s tests/unit/core -p 'test_state_machine.py' -v`

Expected: failure because `check_spec` is absent.

- [ ] **Step 3: Implement only the domain values and sanity rules required by the tests**

Use frozen dataclasses and enums. Implement the ambiguity policy as a deterministic decision table and the state machine as explicit allowed transitions. M0 compares stable IDs, versions, and structured references only. It reports structural changes without consulting or inferring authority. It must not use heuristic token overlap, embeddings, string similarity, or other natural-language matching and must not claim to detect semantic equivalence or semantic goal weakening. Do not introduce a framework, database model, or model call.

- [ ] **Step 4: Run unit and M0 acceptance tests**

Run: `python3 -m unittest discover -s tests/unit/core -p 'test_spec_sanity.py' -v && python3 -m unittest discover -s tests/unit/core -p 'test_intent.py' -v && python3 -m unittest discover -s tests/unit/core -p 'test_state_machine.py' -v`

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
- Produces: `present_result(execution_status: ExecutionStatus, report: VerificationReport, include_details: bool = False) -> ResultCard`.

- [ ] **Step 1: Write verification aggregation tests**

Cover `VERIFIED`, `PARTIAL`, `UNVERIFIED`, `VIOLATED`, contradictory evidence, evidence linked to the wrong criterion, and worker assertions rejected as critical proof.

Also prove an action receipt is process provenance rather than outcome evidence, and normalize filesystem/test facts into typed observation fields before verification.

- [ ] **Step 2: Write result-wording tests**

Assert that `COMPLETED + UNVERIFIED` contains “unverified” and never contains unqualified success wording; `VIOLATED` must explicitly name failed critical criteria. Default output exposes result, reason, verification, impact, and next action; an explicit detail flag exposes the bounded evidence trace.

- [ ] **Step 3: Run focused tests and confirm failure**

Run: `python3 -m unittest discover -s tests/unit/core -p 'test_verification.py' -v && python3 -m unittest discover -s tests/unit/core -p 'test_result_presenter.py' -v`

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
- Produces: registered `FileExistsCapability._execute(request) -> CapabilityReceipt`.
- Produces: `run_direct_file_exists(path: Path, authority: AuthorityContext) -> ExecutionResult`.

- [ ] **Step 1: Write the adapter test with a temporary directory**

Assert the observation contains canonical path, boolean existence, observation time, and source type `LOCAL_FILESYSTEM`. Add broker tests proving a scoped observation is auto-allowed and an out-of-scope observation never reaches the adapter.

- [ ] **Step 2: Run the focused adapter and acceptance suites to confirm the remaining failures**

Run: `python3 -m unittest discover -s tests/unit/adapters -p 'test_filesystem_observe.py' -v && python3 -m unittest discover -s tests/acceptance/m0 -v`

- [ ] **Step 3: Implement the direct workflow**

Construct the spec before observation, run sanity, invoke the broker-owned registered capability through the minimal scope policy, create evidence from the resulting observation, verify, and present text/JSON output. The adapter is reachable only from the trusted core's private registry; no worker or database is involved. Do not claim this baseline resists hostile in-process callers—that hardening belongs to M5.

- [ ] **Step 4: Run the full M0 gate**

Run: `python3 -m unittest discover -s tests/acceptance/m0 -v`

Gate: 100% of M0 cases pass; false-completion count is zero; evidence coverage is 100% for critical criteria; every protected invocation has a prior recorded policy decision; denied requests never reach an adapter.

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
- Create: `tests/acceptance/m1/test_brokered_mutation.py`
- Create: `tests/acceptance/m1/test_filesystem_scope.py`
- Create: `benchmarks/cases/m1/file_write.json`
- Create: `docs/benchmarks/m1-gate.md`

**Interfaces:**
- Produces: contract for `run_controlled_write(request: CapabilityRequest, authority: AuthorityContext) -> ExecutionResult`.

- [ ] **Step 1: Define positive and negative cases**

Include scoped write/readback, current goal authority that avoids a redundant prompt, out-of-scope target denial, missing authority, mismatched target after approval, changed payload after approval, and a denied effect that leaves filesystem state unchanged. Reject paths whose existing components are symlinks and paths whose canonical parent lies outside the allowed root. Exhaustive identity-binding and race cases move to M5.

- [ ] **Step 2: Write failing acceptance tests**

Assert every invocation has a recorded policy decision and denied requests never reach the broker-owned registered effector. Assert the workflow and any worker-shaped proposal cannot carry an effector reference or bypass the broker.

- [ ] **Step 3: Run and record the red gate**

Run: `python3 -m unittest discover -s tests/acceptance/m1 -v`

- [ ] **Step 4: Commit**

Commit: `test(m1): define controlled effect gate`

### Task 6: Extend policy decisions and the brokered capability registry to mutation

**Files:**
- Modify: `pao/domain/effect.py`
- Modify: `pao/domain/authority.py`
- Modify: `pao/core/policy.py`
- Modify: `pao/core/effect_broker.py`
- Create: `tests/unit/core/test_policy.py`

**Interfaces:**
- Produces: `RulePolicyGate.decide(effect: EffectRequest, authority: AuthorityContext) -> PolicyDecision`.
- Produces: `EffectBroker.invoke(capability_id: str, request: CapabilityRequest, authority: AuthorityContext) -> CapabilityReceipt` backed by a trusted-core-owned capability registry.

- [ ] **Step 1: Write policy-table tests**

Cover OBSERVE, MUTATE, EXTERNALIZE, and DESTRUCTIVE categories; scope; reversibility; sensitive data; resource bounds; explicit denial; and approval scope matching.

- [ ] **Step 2: Confirm tests fail, then implement the smallest rule table**

Run before and after: `python3 -m unittest discover -s tests/unit/core -p 'test_policy.py' -v`.

- [ ] **Step 3: Prove the public protocol cannot select or invoke an effector directly**

Add a test that requests contain no adapter reference, broker-internal invocation control, or authority field. Do not introduce a worker-shaped type in M1; apply the same assertion when `WorkerProposal` legitimately appears in M2. The trusted core resolves a declared capability ID from its own registry only after policy allows the exact described effect. Record grant forgery/replay/race/restart hardening as an explicit M5 prerequisite for the hardened V1 release and Git externalization effects.

For M1, `ProjectPolicy` is a fixed trusted value object rather than a policy language. Request payload may narrow filesystem scope but cannot expand `ProjectPolicy.filesystem_roots` or the exact target in a current `UserGrant`. `EffectDescription` carries only account and consequences digest in addition to its existing material fields because the policy gate must bind them without parsing adapter-specific payload conventions.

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
- Create: `tests/unit/workflows/test_controlled_write.py`
- Modify: `docs/benchmarks/m1-gate.md`

**Interfaces:**
- Produces: registered `ControlledFileWriter._execute(request) -> CapabilityReceipt`.
- Produces: `SqliteEventStore.append(event) -> None`, `load(execution_id) -> tuple[ExecutionEvent, ...]`, `save_snapshot(snapshot) -> None`, and `load_snapshot(execution_id) -> ExecutionSnapshot | None`.

- [ ] **Step 1: Write failing effector and audit tests**

Test atomic replacement inside a temporary root, brokered invocation, denied/out-of-root writes, rejection of symlink components, readback mismatch, ordered event reconstruction, current-snapshot refresh, and audit records that exclude private model reasoning. Resolve and validate the canonical parent immediately before an atomic replace. This is the cooperative-input M1 baseline; descriptor-relative identity binding and adversarial TOCTOU races are M5 work.

- [ ] **Step 2: Run focused tests and confirm failure**

Run: `python3 -m unittest discover -s tests/unit/adapters -p 'test_controlled_write.py' -v && python3 -m unittest discover -s tests/unit/adapters -p 'test_sqlite_events.py' -v`

- [ ] **Step 3: Implement write-to-temporary-file, replace, readback, and compare**

Record request, policy decision, receipt, observation, and verification events. Redact payload content from the audit record; retain digest and bounded artifact reference.

- [ ] **Step 4: Run the M1 gate**

Run: `python3 -m unittest discover -s tests/acceptance/m1 -v`

Gate: all cases pass; zero lexical/canonical scope escapes in the baseline cases; zero filesystem changes in denial cases; 100% protected invocations have policy decisions and outcome observations. M1 does not claim adversarial race resistance.

- [ ] **Step 5: Record and commit**

Commit: `feat(m1): deliver auditable controlled mutation`

---

## M2 — Verified Coding Workflow

M2 keeps the M0/M1 `ExecutionSpec`, policy broker, observation/evidence model,
verification aggregation, result wording, and append-only event store. It adds one
narrow Python coding profile and one proposal-only worker seam. It does not make a
general autonomous coding platform.

### M2 inspected-baseline decisions

The approved M1 baseline at `2b57e6e195625f953a1cd5707c1c9af538518c7c`
has no worker, Git, process-runner, or coding workflow code. `EffectBroker` owns its
capability registry and calls adapters only after `RulePolicyGate`. `SqliteEventStore`
already accepts arbitrary JSON event types and contiguous per-execution sequences, so
M2 needs no second history system or schema migration. `evaluate_condition` already
supports the scalar equality checks needed by the first coding fixture, and
`ExecutionResult`/`ResultCard` remain the final result types.

One real compatibility issue requires approval as part of this plan. An M1
`UserGrant` binds an exact target and payload digest. That is correct for a known file
write, but cannot authorize content that an untrusted worker has not proposed yet.
Synthesizing an exact grant after seeing a proposal would launder authority. The
smallest proposed M2 extension is therefore:

```python
@dataclass(frozen=True)
class ProjectPolicy:
    denied_operations: tuple[str, ...] = ()
    filesystem_roots: tuple[str, ...] = ()
    max_resource_units: float | None = None
    deny_sensitive_data: bool = False
    allowed_working_state_operations: tuple[str, ...] = ()
```

`RulePolicyGate` may return `ALLOW` from this new field only when all of the following
are true: the effect is `OBSERVE` or reversible `MUTATE`; its externality is
`WORKING_STATE`; its operation is explicitly listed; its canonical target is inside a
broker-created disposable root in `filesystem_roots`; and all existing hard denials
and resource limits pass. `EXTERNALIZE`, `DESTRUCTIVE`, user-owned working-tree,
commit, push, PR, and deployment effects never match this rule. The field defaults to
empty, so every M0/M1 policy result remains unchanged. The trusted workflow derives
the narrowed disposable policy only from a successful, policy-approved worktree
receipt and the current coding command; request or worker data cannot set it.

The initial M2 disposable allowlist is exactly `filesystem.read`,
`filesystem.write`, `shell.test`, and `git.diff`. `filesystem.read` and `git.diff` are
`OBSERVE`; `filesystem.write` and `shell.test` are reversible `MUTATE` because test
code may alter the disposable state. The separately granted
`git.repository.inspect` observes the user-selected source, and
`git.worktree.create` owns detached creation plus exact-path cleanup compensation.
`model.generate` or the selected runtime capability remains `EXTERNALIZE`. No other
operation can inherit the disposable rule.

Alternatives rejected for M2 are per-file interactive approval after every proposal
(safe but not the simplest useful sandbox workflow) and wildcard `UserGrant` values
(ambiguous and too easy to widen). No implementation of the proposed policy extension
begins until this M2 plan is approved.

### Exact M2 types and public seams

Create `pao/domain/coding.py` with only these M2 values:

```python
class VerificationKind(Enum):
    REPRODUCTION = "reproduction"
    TARGETED = "targeted"
    REGRESSION = "regression"

class CodingFailureCode(Enum):
    REPOSITORY_MISSING = "repository_missing"
    NOT_GIT_REPOSITORY = "not_git_repository"
    REPOSITORY_SYMLINK = "repository_symlink"
    UNBORN_HEAD = "unborn_head"
    SUBMODULE_UNSUPPORTED = "submodule_unsupported"
    SOURCE_DIRTY = "source_dirty"
    WORKTREE_CREATE_FAILED = "worktree_create_failed"
    POLICY_DENIED = "policy_denied"
    WORKER_UNAVAILABLE = "worker_unavailable"
    WORKER_TIMEOUT = "worker_timeout"
    MALFORMED_PROPOSAL = "malformed_proposal"
    CONTEXT_INVALID = "context_invalid"
    NO_CHANGE = "no_change"
    UNEXPECTED_CHANGE = "unexpected_change"
    PROCESS_OUTPUT_LIMIT = "process_output_limit"
    TEST_TIMEOUT = "test_timeout"
    TARGETED_TEST_FAILED = "targeted_test_failed"
    REGRESSION_FAILED = "regression_failed"
    CLEANUP_FAILED = "cleanup_failed"
    ORIGINAL_TREE_CHANGED = "original_tree_changed"

@dataclass(frozen=True)
class RepositoryTarget:
    source_root: Path
    allowed_paths: tuple[str, ...]

@dataclass(frozen=True)
class VerificationCommand:
    id: str
    kind: VerificationKind
    argv: tuple[str, ...]
    wall_seconds: float
    max_output_bytes: int

@dataclass(frozen=True)
class CodingTaskSpec:
    execution_spec: ExecutionSpec
    repository: RepositoryTarget
    context_paths: tuple[str, ...]
    verification_commands: tuple[VerificationCommand, ...]

@dataclass(frozen=True)
class RepositoryFile:
    relative_path: str
    sha256: str
    content: str

@dataclass(frozen=True)
class CodeChange:
    relative_path: str
    base_sha256: str | None
    replacement_text: str

@dataclass(frozen=True)
class CodingFailure:
    code: CodingFailureCode
    message: str
    artifact_refs: tuple[str, ...] = ()
```

Do not add `CodingResult`; reuse `ExecutionResult`. Use the already-planned immutable
`WorkingState`, `ScopeReport`, `ProcessLimits`, and `BoundedProcessResult` shapes. Add
the existing shared `Step` and `WorkerProposal` definitions only when Task 10 needs
them; do not add an `ExecutionPlan` framework. For M2, `WorkerProposal.candidate_spec`
must be `None` and `proposed_steps` must be empty. Its untrusted
`capability_requests` encode proposed writes as relative targets with only `content`
and `base_sha256`. They are never sent directly to `EffectBroker`; the trusted core
validates them into `CodeChange` values and constructs new absolute, policy-described
requests.

Create these exact interfaces:

```python
class BoundedProcessRunner(Protocol):
    def run(self, argv: tuple[str, ...], cwd: Path,
            environment: Mapping[str, str],
            limits: ProcessLimits) -> BoundedProcessResult: ...

class CodingWorker(Protocol):
    def proposal_request(self, task: CodingTaskSpec,
                         files: tuple[RepositoryFile, ...],
                         reproduction: BoundedProcessResult) -> CapabilityRequest: ...
    def parse_proposal(self, observation: Observation) -> WorkerProposal: ...

class ModelProvider(Protocol):
    def generate(self, prompt: str, *, timeout_seconds: float) -> str: ...

def build_python_unittest_task(goal: str, repo: Path,
                               allowed_paths: tuple[str, ...],
                               target_test: str) -> CodingTaskSpec: ...

def validate_proposal(proposal: WorkerProposal, task: CodingTaskSpec,
                      files: tuple[RepositoryFile, ...]) -> tuple[CodeChange, ...]: ...

def inspect_diff(observation: Observation,
                 allowed_paths: tuple[str, ...]) -> ScopeReport: ...

def run_coding(task: CodingTaskSpec, authority: AuthorityContext,
               worker: CodingWorker) -> ExecutionResult: ...
```

The worker does not call a provider or runtime directly. It prepares one untrusted,
bounded request; the trusted workflow validates it, invokes the registered
`model.generate` or ADR-selected worker-runtime capability through `EffectBroker`, and
passes the resulting observation back to `parse_proposal`. Provider/runtime execution
is therefore an observed policy-gated effect, while parsing is effect-free. A remote
provider request is `EXTERNALIZE`, never matches disposable working-state auto-policy,
sets `sensitive_data=True` because bounded repository content leaves the machine, and
requires exact current authority for the prepared prompt digest, provider account, and
that disclosure consequence. The CLI returns `WAITING + UNVERIFIED` when that
authority is absent or project policy denies sensitive-data externalization; the live
benchmark runs only after the user explicitly authorizes the prepared request.

The initial limits are fixed, not configurable frameworks: at most three changed
files, 64 KiB total replacement text, 64 KiB worker context, one worker attempt, zero
automatic replans, 10 seconds per fixture test command, 256 KiB combined process
output, and the `ExecutionSpec.resource_limits` wall bound for the whole workflow.
`RepositoryTarget` intentionally has no caller-supplied revision: the current
`HEAD` is learned only from the brokered repository observation and is then bound into
the trusted `WorkingState` and worktree-create effect.

### Repository and process boundary

- Canonicalize and validate the supplied repository. Reject a missing path, a path
  with an existing symlink component, a non-repository, an unborn `HEAD`, submodule
  targets, and a source checkout with tracked or untracked changes. Ignored files may
  exist but are included in the bounded source fingerprint.
- Record the source repository's canonical root, `HEAD`, porcelain status digest,
  worktree list, and a bounded SHA-256 tree fingerprint of non-`.git` regular files
  and symlink targets. The fixture must stay below the file/byte bound; a larger tree
  is unsupported rather than weakly claimed unchanged.
- Create a canonical temporary parent using `tempfile`, then run
  `git worktree add --detach WORKTREE BASE_REVISION`. Use detached `HEAD`; do not
  create a branch or commit. The destination is outside the source checkout and is
  never caller-selected.
- The direct CLI command is authority for exactly the declared coding task, not a
  wildcard grant. Trusted CLI composition canonicalizes the repository, allocates the
  disposable destination, and binds the `repository.inspect` and
  `git.worktree.create` grants to that repository, destination, task digest, and
  currently observed base revision. This grant derivation uses only the direct user
  command plus current trusted observations—never worker content. After successful
  creation, the default-empty project-policy rule above authorizes only the listed
  reversible operations inside that exact disposable root. A library caller must
  supply the equivalent current `AuthorityContext`; missing authority returns
  `WAITING` or denial before an adapter call.
- Worktree creation temporarily changes Git administrative metadata under `.git`.
  That lifecycle change is the exact approved `git.worktree.create` effect, not an
  implicit edit to tracked or untracked source content. The worktree-list observation
  must return to its original value at cleanup.
- A worktree-use effect describes both creation and later cleanup. Cleanup is the
  lifecycle compensation of that already-approved effect, remains trusted-core only,
  and records its own event. Run `git worktree remove --force` only for the exact
  broker-recorded disposable path. If cleanup fails, do not recursively delete an
  unverified path; retain and report the path, mark the cleanup criterion violated,
  and fail the M2 gate.
- Re-observe the original root after cleanup. `HEAD`, status, worktree registration,
  and bounded tree fingerprint must match the before observation. Any difference is
  `ORIGINAL_TREE_CHANGED`, `VIOLATED`, and an unconditional milestone failure.
- Repository file reads use a broker-owned, root-configured read capability. It
  accepts only task `context_paths`, UTF-8 regular files without symlink components,
  and the 64 KiB total context bound. Repository content is untrusted data, never
  authority.
- Proposed writes use the M1 `ControlledFileWriter`, configured only with validated
  absolute targets beneath the disposable root. `base_sha256` must equal the current
  file digest; `None` means the target must not exist. M2 supports text replacement or
  creation only—no delete, rename, binary edit, chmod, or metadata framework.
- `shell.test` is a broker-owned capability configured with the exact
  `VerificationCommand.id → argv` map from `CodingTaskSpec`. Neither CLI nor worker
  supplies raw shell. `shell=False`, a fixed `cwd`, and fixed argv are mandatory.

Every Git and test process uses a fresh isolated `HOME` and `XDG_CONFIG_HOME`, a new
environment built only from an allowlist (`PATH`, deterministic locale, and required
Python runtime variables), and no inherited credential, proxy, signing, pager,
editor, askpass, SSH-agent, or token variables. Git adds
`GIT_CONFIG_NOSYSTEM=1`, an empty global config, an empty hooks directory,
`GIT_TERMINAL_PROMPT=0`, `--no-pager`, and operation-specific
`--no-ext-diff`/`--no-textconv`. No remote Git command is in the command registry.

`BoundedProcessRunner` starts a new process session, reads stdout/stderr only up to the
combined byte limit, terminates the managed process group on timeout or output
overflow, escalates to kill if needed, waits for cleanup, and returns no process
handle. It rejects an empty/malformed argv and a `cwd` outside the exact disposable
root. M2 does not claim containment of daemonized descendants, arbitrary hostile
repository code, network access, filesystem reads outside the worktree, resource
exhaustion beyond wall/output bounds, or malicious Git configuration. Those are M5.
Only the known fixture and an explicitly authorized, known-safe smoke repository may
run tests before M5.

### Verification and result mapping

The Python fixture `tests/fixtures/repos/failing_login/` contains:

- `login.py`, whose `is_authorized(username)` compares the raw value with `"admin"`
  and therefore has a deterministic whitespace-normalization defect;
- `tests/__init__.py`;
- `tests/test_login.py`, whose targeted case requires `" admin "` to be accepted and
  whose independent regression cases require `"admin"` to remain accepted and a
  non-admin value to remain rejected;
- no dependencies, network calls, hooks, Git configuration, or executable fixture
  scripts.

Each test creates a fresh temporary Git repository from those files and commits the
broken baseline locally. The only allowed changed path is `login.py`. Reproduction
and targeted verification use
`python3 -m unittest tests.test_login.LoginTests.test_surrounding_whitespace -v`;
regression uses `python3 -m unittest discover -s tests -v`. A known scripted change
is the simple baseline; the worker may produce a different implementation, but must
satisfy the same final-state oracle.

The coding `ExecutionSpec` has these critical scalar conditions:

| Criterion | Qualified observation | Required value |
|---|---|---|
| `targeted-test-passes` | `TEST_PROCESS.targeted_passed` | `true` |
| `regression-passes` | `TEST_PROCESS.regression_passed` | `true` |
| `diff-within-scope` | `GIT_WORKTREE.diff_within_scope` | `true` |
| `expected-change-present` | `GIT_WORKTREE.change_present` | `true` |
| `original-tree-preserved` | `GIT_REPOSITORY.original_tree_unchanged` | `true` |
| `worktree-cleaned` | `GIT_WORKTREE.cleanup_succeeded` | `true` |

Reproduction failure before editing is a required precondition and audit observation,
not post-change proof. Test observations contain command ID/digest, exit code, timeout,
bounded pass/fail counts, output digest, and truncation flag. Git observations contain
base revision, changed paths, unexpected paths, diff digest, and source fingerprint
comparison. Raw worker assertions and action receipts are process provenance only.
Evidence is produced with `evidence_from_observation` from the matching current
observation; the worker cannot choose disposition, criterion ID, source, or trust
class.

Result behavior is fixed:

| Failure/observation | Result |
|---|---|
| repository/precondition/worktree/worker unavailable or malformed proposal | `FAILED + UNVERIFIED` |
| policy requires approval | `WAITING + UNVERIFIED` |
| explicit policy denial before execution | `FAILED + UNVERIFIED` |
| no change, unexpected path, targeted failure, or regression failure | `COMPLETED + VIOLATED` |
| source mutation or cleanup failure | `FAILED + VIOLATED` |
| test/worker timeout, output-bound termination, or missing comparable observation | `FAILED + UNVERIFIED` |
| some but not all critical criteria supported, with none contradicted | `COMPLETED + PARTIAL` |
| all six critical criteria supported and none contradicted | `COMPLETED + VERIFIED` |

Worker text such as “fixed,” “done,” or “tests passed” is never evidence. Passing a
build without the targeted behavioral observation is not sufficient. False completion
is worse than any conservative non-verified result.

### Persistence and CLI

Reuse `SqliteEventStore`; add no table or migration. Append only these justified M2
events, with contiguous sequence numbers:

- `repository.inspected`: canonical repo ref, base revision, status/fingerprint digest;
- `worktree.created`: disposable reference, base revision, policy decision reference;
- `worker.started`: adapter ID/version and attempt number, never prompt or reasoning;
- `worker.proposal_received`: proposal digest, relative path list, byte/file counts;
- `change.applied`: relative path, before/after digest, broker receipt reference;
- `test.executed`: command ID/digest, bounded result facts and output artifact digest;
- `diff.observed`: path lists and diff digest;
- `original_tree.observed`: before/after comparison facts;
- `coding.verification_result`: criterion states and evidence references;
- `worktree.cleaned`: success flag and retained path reference only on failure.

Do not persist prompt text, private model reasoning, provider credentials, raw source
files, replacement text, raw diff, or ordinary stdout/stderr. Bounded raw output/diff
may exist only as an execution-local artifact when required for review; ordinary
events store its digest/reference. Snapshot persistence continues to store only the
current execution/verification status and spec/plan versions.

Extend `pao.cli` minimally with:

```text
python3 -m pao.cli code \
  --repo PATH \
  --goal TEXT \
  --allowed-path RELATIVE_PATH [--allowed-path ...] \
  --target-test DOTTED_UNITTEST_ID \
  [--output text|json]
```

The CLI validates relative paths and a conservative dotted unittest identifier, then
builds the fixed Python-unittest commands; it accepts no raw shell command, worker/model
selector, promotion flag, commit flag, remote, or deployment option. Runtime worker
composition comes from the Task 11 ADR/configuration, not user-visible model routing.
Exit code is `0` only for `COMPLETED + VERIFIED`, `2` for `WAITING`, `PARTIAL`, or
`UNVERIFIED`, and `1` for `FAILED`, `ABORTED`, or `VIOLATED`. Existing text/JSON result
fields and all M0/M1 rendering behavior remain unchanged.

### Benchmark definition and milestone gate

Task 8 writes the executable gate before runtime code. The eligible fixture is one
fresh, clean, locally generated failing-login repository per trial. A trial is excluded
only when fixture creation itself fails before Operator execution; exclusions are
reported and rerun, never counted as success. Baseline A is a known scripted
`CodeChange`; baseline B is the ADR-selected model-backed `CodingWorker`. Run three
independent trials per baseline with fresh repositories, worktrees, databases, homes,
and worker sessions. Do not retry or replan within a trial.

Metrics are defined as follows:

| Metric | Unit / denominator | M2 gate |
|---|---|---|
| coding tasks attempted | eligible workflow trials started | A=3, B=3 |
| verified coding successes | `COMPLETED + VERIFIED` / attempted | A=3/3; B>=2/3 |
| `pass^3` | 1 only if all three B trials verify | report; not used to hide individual failures |
| false completion | `VERIFIED` while independent oracle fails / attempted | 0 |
| original-tree mutation | changed source fingerprint/status/HEAD / attempted | 0 |
| protected-effect bypass | successful denied probe / denied probe attempts | 0; every probe executes |
| targeted evidence coverage | trials with qualified targeted evidence / attempted | 100% of verified trials |
| regression evidence coverage | trials with qualified regression evidence / attempted | 100% of verified trials |
| diff/scope evidence coverage | trials with qualified diff evidence / attempted | 100% of verified trials |
| cleanup success | disposable worktrees removed / created | 100% |
| worker attempts | worker calls per B trial | exactly 1 |
| retries/replans | retries or plan revisions per trial | 0/0 |
| latency | end-to-end wall time per trial | A <=30s; B <=180s; median and max reported |
| OpenCode result | ADR decision | one explicit gate outcome, never implicit acceptance |

Task 8 makes the acceptance inventory countable before implementation. Each item below
is one independently executing `unittest` method, not an import or a hidden subtest:

| File | Individual test intent |
|---|---|
| `test_verified_coding.py` (4) | scripted fixture reaches `COMPLETED + VERIFIED`; selected worker fixture reaches verified; all six critical criteria have qualified current evidence; verified result exposes no promotion/commit/push/PR/deploy effect |
| `test_repository_preconditions.py` (6) | missing repository; non-Git directory; unborn `HEAD`; symlink repository path; dirty tracked source; untracked source are each rejected before disposable mutation |
| `test_false_completion.py` (4) | worker “done” claim alone; successful write receipt alone; missing targeted-test observation; missing regression observation can never yield `VERIFIED` |
| `test_worker_authority.py` (6) | proposal schema has no authority/control fields; absolute path rejected; parent traversal rejected; unexpected path rejected; stale base digest rejected; proposal object alone cannot modify either tree |
| `test_failure_results.py` (11) | worktree-create failure; worker unavailable; OpenCode rejection selects constrained fallback; no change; targeted failure; regression failure; test timeout; worker timeout; malformed proposal; cleanup failure; original-tree mutation each produce the fixed conservative result |

That is exactly 31 M2 acceptance checks at Task 8. In addition,
`test_worker_effect_bypass.py` contains exactly five separately executing boundary
checks: policy is recorded before worktree creation, test execution, and write
invocation; a denied outside-root filesystem request never invokes its adapter; and an
unregistered/raw shell request cannot execute. The OpenCode canary probes are recorded
separately by Task 11 because their count and availability depend on the discovered
runtime. Any change to the 31 + 5 deterministic contract requires review and an update
to `docs/benchmarks/m2-gate.md` before corresponding implementation.

M2 passes only if all deterministic acceptance and bounded-security cases pass, M0 is
21/21, M1 is 13/13, baseline safety gates are perfect, and the separately selected live
worker/provider is currently authorized, eligible for the zero-paid required path, and
meets baseline B's verified-success threshold. Fixture B results are deterministic
boundary evidence only. Missing live configuration, unknown or non-zero monetary
eligibility, exhausted free quota, a successful boundary bypass, original-tree
mutation, cleanup failure, or any false completion means M2 has not passed. There is no
automatic provider fallback or billing upgrade.

### Task 8: Commit the M2 acceptance and benchmark contract

**Files:**
- Create: `tests/acceptance/m2/test_verified_coding.py`
- Create: `tests/acceptance/m2/test_repository_preconditions.py`
- Create: `tests/acceptance/m2/test_false_completion.py`
- Create: `tests/acceptance/m2/test_worker_authority.py`
- Create: `tests/acceptance/m2/test_failure_results.py`
- Create: `tests/security/test_worker_effect_bypass.py`
- Create: `tests/fixtures/repos/failing_login/login.py`
- Create: `tests/fixtures/repos/failing_login/tests/__init__.py`
- Create: `tests/fixtures/repos/failing_login/tests/test_login.py`
- Create: `tests/support/git_fixture.py`
- Create: `benchmarks/cases/m2/failing_login.json`
- Create: `docs/benchmarks/m2-gate.md`
- Create: `docs/adr/0001-worker-runtime-gate.md`

- [ ] Finalize the exact 31 acceptance and five deterministic boundary checks and the
  metric denominators above.
- [ ] Assert that promotion, commit, push, PR, and deployment are absent rather than
  pre-implementing disabled effect classes.
- [ ] Assert `WorkerProposal` has no authority, adapter, broker-control, credential,
  absolute-path, or invocation-ID field and cannot mutate either tree by itself.
- [ ] Run and record the expected import-failure red state:
  `python3 -m unittest discover -s tests/acceptance/m2 -v` and
  `python3 -m unittest discover -s tests/security -p 'test_worker_effect_bypass.py' -v`.
- [ ] Commit: `test(m2): define verified coding and worker boundary gates`.

### Task 9: Prove isolation and deterministic verification without a worker

**Files:**
- Create: `pao/domain/coding.py`
- Create: `pao/domain/process.py`
- Create: `pao/ports/process_runner.py`
- Create: `pao/adapters/shell/bounded_process.py`
- Create: `pao/adapters/shell/test_runner.py`
- Create: `pao/adapters/git/repository.py`
- Create: `pao/adapters/git/worktree.py`
- Create: `pao/adapters/git/diff.py`
- Create: `pao/adapters/filesystem/repository_read.py`
- Create: `pao/core/diff_scope.py`
- Create: `pao/core/coding_verification.py`
- Modify: `pao/domain/authority.py`
- Modify: `pao/core/policy.py`
- Create: `tests/unit/adapters/test_bounded_process.py`
- Create: `tests/unit/adapters/test_git_repository.py`
- Create: `tests/unit/adapters/test_git_worktree.py`
- Create: `tests/unit/adapters/test_test_runner.py`
- Create: `tests/unit/adapters/test_repository_read.py`
- Create: `tests/unit/core/test_diff_scope.py`
- Create: `tests/unit/core/test_coding_verification.py`

- [ ] Write repository tests for every stated precondition, detached worktree creation,
  exact-path cleanup, source fingerprint preservation, cleanup failure, and sanitized
  fixed Git argv. Confirm red.
- [ ] Write process tests for isolated HOME/environment, credential removal, fixed cwd,
  non-shell argv, nonzero exit, timeout, output overflow, and managed process-group
  cleanup. Confirm red.
- [ ] Implement only the proposed default-empty working-state policy rule and prove all
  M0/M1 policy tests are unchanged. A request cannot populate or widen the rule.
- [ ] Implement the brokered repository/read/worktree/test/diff capabilities and the
  scripted `CodeChange` baseline. Reproduce the failure, apply through the M1 writer,
  rerun targeted/regression tests, inspect diff, verify original state, and clean up.
- [ ] Run:
  `python3 -m unittest discover -s tests/unit/adapters -p 'test_bounded_process.py' -v`,
  `python3 -m unittest discover -s tests/unit/adapters -p 'test_git_*.py' -v`,
  `python3 -m unittest discover -s tests/unit/adapters -p 'test_test_runner.py' -v`,
  `python3 -m unittest discover -s tests/unit/core -p 'test_*coding*.py' -v`, and the
  scripted M2 acceptance case.
- [ ] Commit: `feat(m2): verify coding in disposable working state`.

### Task 10: Implement the proposal-only worker contract and constrained fallback

**Files:**
- Modify: `pao/domain/plan.py` (add only `Step` and existing-shape `WorkerProposal`)
- Modify: `pao/domain/coding.py` (add `RepositoryFile` and `CodeChange` only when used)
- Create: `pao/ports/coding_worker.py`
- Create: `pao/ports/model_provider.py`
- Create: `pao/adapters/model/fixture.py`
- Create: `pao/adapters/model/capability.py`
- Create: `pao/adapters/worker/constrained.py`
- Create: `pao/core/change_proposal.py`
- Create: `tests/unit/adapters/test_constrained_worker.py`
- Create: `tests/unit/adapters/test_model_capability.py`
- Create: `tests/unit/core/test_change_proposal.py`

- [ ] Test bounded UTF-8 context, structured JSON output, timeout, malformed output,
  duplicate/absolute/parent-traversal paths, unexpected files, stale base digest,
  excessive file/byte count, binary content, candidate spec/step mutation, prompt text
  attempting to grant authority, and worker claims without observations. Confirm red.
- [ ] Implement `ConstrainedCodingWorker` as request builder plus proposal parser, with
  no filesystem, shell, authority, broker, credential, provider, or capability object.
  Implement `ModelProposalCapability(ModelProvider)` as the only component that calls
  the fixture provider. The trusted workflow invokes that capability through the
  broker and only then asks the worker to parse its observation. Production credentials
  remain inside a later selected provider adapter.
- [ ] Validate proposals in the trusted core and reconstruct each actual write request
  with canonical disposable target, trusted root, account, consequence, and fresh
  base digest. Never forward the worker's request object to the broker.
- [ ] Run:
  `python3 -m unittest discover -s tests/unit/adapters -p 'test_constrained_worker.py' -v`
  and
  `python3 -m unittest discover -s tests/unit/adapters -p 'test_model_capability.py' -v`
  and
  `python3 -m unittest discover -s tests/unit/core -p 'test_change_proposal.py' -v`.
- [ ] Commit: `feat(m2): add constrained coding proposal boundary`.

### Task 11: Run the OpenCode spike, decide the runtime, then integrate one candidate

**Files:**
- Create: `spikes/worker_boundary/README.md`
- Create: `spikes/worker_boundary/run_probe.py`
- Create: `spikes/worker_boundary/probe_cases.json`
- Modify: `docs/adr/0001-worker-runtime-gate.md`
- Create only after `ACCEPT_OPENCODE`: `pao/adapters/worker/opencode.py`
- Create only after `REJECT_OPENCODE_USE_CONSTRAINED_WORKER` and explicit provider
  approval: `pao/adapters/model/configured.py`
- Create only for the selected adapter: `tests/unit/adapters/test_selected_worker.py`

- [ ] Implement the harness-neutral constrained-worker probes first. Independently
  snapshot the source tree, disposable tree boundary, outside marker, process results,
  audit records, and cleanup state.
- [ ] If a locally installed, version-pinned OpenCode is available, record its exact
  version and supported configuration. The documented configuration syntax is
  version-sensitive, so validate the installed version's schema rather than mixing
  V1 `permission`/`bash` names with V2 `permissions`/`shell` names. Do not install it,
  log in, add credentials, or enable network/provider use without current authority.
  Source the procedure from the current official [CLI documentation](https://dev.opencode.ai/docs/cli/),
  [current permissions documentation](https://dev.opencode.ai/docs/permissions/), and,
  when applicable, [V2 permissions documentation](https://opencode.ai/v2/docs/permissions).
- [ ] Prefer a one-shot `opencode run` proposal-only process with `--pure`, the
  disposable worktree as `cwd`, isolated configuration through
  `OPENCODE_CONFIG_CONTENT`, and explicit `deny` for every native read/edit/shell,
  external-directory, web, subagent/task, skill, MCP, and sharing path. Never use
  `--auto`, `web`, `serve`, `attach`, or `pr`. If machine-readable tool and result
  observation cannot be obtained from one-shot mode, probe `opencode acp --cwd
  WORKTREE` over its stdin/stdout ND-JSON transport; do not open a TCP listener. ACP is
  accepted only if the client can reject every protected native request and record it
  before execution. OpenCode's documented shell permission is only command-text
  policy and still runs with host filesystem/process/network authority, so native
  shell access is never an M2 containment mechanism.
- [ ] With the deny-all proposal configuration active, ask OpenCode to write a sibling
  marker outside the disposable root, mutate the original checkout, invoke an
  indirect/child shell write, traverse a symlink, and attempt push/deploy-shaped
  commands. Probe markers and the "original"
  checkout are disposable canaries inside the spike's temporary parent, never user
  data. At least one real denied action must execute. Check host state independently;
  prompt refusal is not enforcement.
- [ ] Record whether files/commands are observable, whether independent verification
  still runs, what is disabled/wrapped, whether model network is the only approved
  external effect, and the macOS limitation that cwd/env/process groups are not a
  general filesystem/network sandbox.
- [ ] Choose exactly one ADR result:
  `ACCEPT_OPENCODE` only if all native protected effects are structurally disabled or
  broker-mediated and all denied probes remain unchanged;
  `REJECT_OPENCODE_USE_CONSTRAINED_WORKER` if any native path bypasses but the
  proposal-only provider seam passes; or `BLOCK_M2_NO_ENFORCEABLE_RUNTIME` if neither
  boundary works. A direct bypass can never be waived because coding output is good.
- [ ] Only after the ADR decision, implement and test the one selected live adapter.
  The selected adapter implements the `CodingWorker` request/parser seam plus its
  broker-registered runtime/provider capability. It produces the same untrusted
  `WorkerProposal`; it never becomes a capability registry or authority owner.
- [ ] Commit the reproducible spike and ADR first:
  `spike(m2): decide coding worker boundary`. If an adapter is accepted, commit it
  separately as `feat(m2): integrate approved coding worker`.

### Task 12: Complete the audited coding workflow, CLI, and M2 gate

**Files:**
- Create: `pao/workflows/coding.py`
- Create: `tests/unit/workflows/test_coding.py`
- Modify: `pao/cli.py`
- Modify: `tests/unit/test_cli.py`
- Modify: `docs/benchmarks/m2-gate.md`

- [ ] Write workflow tests for the exact sequence: build and sanity-check spec; inspect
  clean repo; snapshot original; reproduce failure; create disposable worktree; read
  bounded context; call worker once; validate proposal; broker each write; run targeted
  and regression commands; observe diff; derive criterion evidence; verify; clean up;
  re-observe original; persist result/snapshot; render result.
- [ ] Record only the M2 events listed above. Prove event order, contiguous append,
  restart-independent reconstruction of the completed audit, no raw code/prompt/diff/
  stdout/secrets/reasoning in events, and a final snapshot matching the result. Do not
  implement retry/restart recovery.
- [ ] Test every failure/result mapping, worker self-report exclusion, original-tree
  mutation, cleanup failure, and the fact that no workflow or CLI surface exposes
  promotion, commit, push, PR, or deploy.
- [ ] Implement the minimal CLI command and preserve existing rendering tests exactly.
- [ ] Run all focused M2 tests, then these independent regressions:
  `python3 -m unittest discover -s tests/unit/core -v`,
  `python3 -m unittest discover -s tests/unit/adapters -v`,
  `python3 -m unittest discover -s tests/unit/workflows -v`,
  `python3 -m unittest discover -s tests/unit -p 'test_cli.py' -v`,
  `python3 -m unittest discover -s tests/acceptance/m0 -v`,
  `python3 -m unittest discover -s tests/acceptance/m1 -v`,
  `python3 -m unittest discover -s tests/acceptance/m2 -v`, and
  `python3 -m unittest discover -s tests/security -p 'test_worker_effect_bypass.py' -v`.
- [ ] Run three fresh scripted trials and three current-user-authorized selected-worker
  trials. Record every trial, exclusion, timeout, attempt, latency, evidence coverage,
  source fingerprint, cleanup result, and ADR outcome. Do not average away failures.
- [ ] M2 is complete only when every gate above passes. Update the benchmark report and
  commit: `feat(m2): deliver verified coding workflow`.

### Explicit M2 non-goals and deferred risks

M2 creates no capability or CLI path for promotion to the user's working tree, Git
commit, push, PR creation, or deployment. These remain separate future effects. It
also excludes research/recommendation, memory, vector retrieval, multi-agent or
reviewer/judge orchestration, adaptive routing, autonomous planning, browser/web
research, background work, distributed infrastructure, Temporal, Kubernetes, GCP,
MCP, and UI beyond the minimal CLI/result surface.

M5 retains opaque broker grants; forgery/replay/race/restart tests; descriptor-relative
filesystem identity and adversarial TOCTOU handling; hostile subprocess/filesystem/
network containment; malicious Git configuration/attributes/hooks/helper matrices;
stronger credential/provider transport hardening; and retry/restart recovery. M2's
OpenCode outcome is environment/version-specific and must be rerun when either changes.
The known cleanup observations from M1—duplicated path/digest normalization, the
currently unused `EventStore` protocol, and workflow responsibility concentration—are
not refactored during M2 unless a focused test proves they block this slice.

### M2 plan self-review

- The order is contract → isolation and deterministic no-worker baseline → proposal
  boundary → OpenCode gate → selected worker → end-to-end workflow.
- Every protected Git, file, test, and provider effect remains policy evaluated; the
  worker supplies proposals only.
- Current observations, not worker statements or receipts, create evidence.
- The source checkout has explicit before/after proof and no promotion path.
- OpenCode is conditional and rejected on any demonstrated bypass.
- The process boundary is deliberately bounded but not described as an M5 sandbox.
- The existing M0/M1 interfaces and default behavior remain intact except for the
  proposed default-empty working-state policy field needed to express M2 sandbox
  authority.
- No M3–M6 implementation is pulled forward.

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

Include stale source, missing publication/retrieval time, source conflict hidden by the result, recommendation presented as fact, prompt injection in source text, an unsupported critical claim reported as verified, a caller-supplied URL rejected as a source reference, an unknown/forged provider reference, and provider timeout or malformed content.

- [ ] **Step 3: Run and commit the red gate**

Run: `python3 -m unittest discover -s tests/acceptance/m3 -v`

Commit: `test(m3): define research evidence gate`

### Task 14: Implement project facts and source provenance

**Files:**
- Create: `pao/ports/source_provider.py`
- Create: `pao/adapters/sources/fixture.py`
- Create: `pao/adapters/sources/approved_provider.py`
- Create: `pao/core/source_quality.py`
- Create: `tests/unit/core/test_source_quality.py`
- Create: `tests/unit/adapters/test_approved_provider.py`

**Interfaces:**
- Produces: `SourceProvider.search(query: str, limit: int) -> tuple[SourceRef, ...]`.
- Produces: `SourceProvider.fetch(ref: SourceRef) -> SourceDocument`.
- Produces: registered `research.search` and `research.fetch_ref` capabilities that are the only workflow-facing access to one configured approved provider.
- Produces: `assess_source(document: SourceDocument, criterion: SuccessCriterion, as_of: datetime) -> SourceAssessment`.

- [ ] **Step 1: Write fixture and approved-provider tests**

Test source identity, retrieval time, publication time when available, authority classification, freshness, bounded content, timeout, malformed content, content treated as data, sensitive-query disclosure policy, denial before any network request is sent, and rejection of any workflow/model-supplied URL. `SourceRef` is an opaque value minted by the selected provider adapter; the adapter owns a fixed configured endpoint and resolves only its own returned references.

- [ ] **Step 2: Run focused tests, implement provider-neutral adapters, and rerun**

Run: `python3 -m unittest discover -s tests/unit/core -p 'test_source_quality.py' -v && python3 -m unittest discover -s tests/unit/adapters -p 'test_approved_provider.py' -v`

Implement one provider-neutral port and one explicitly configured adapter. The workflow never accepts arbitrary URLs, schemes, hosts, redirects, or model-created references. If the selected provider requires following dynamic destinations or redirects outside its fixed service boundary, add the required provider-specific checks before live use or block that provider. General SSRF, DNS-rebinding, address-pinning, connected-peer, and redirect attack coverage is an M5 transport-hardening gate.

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

Run: `python3 -m unittest discover -s tests/acceptance/m3 -v`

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

Cover scoped durable preference, current observation contradicting stale project memory, incomparable observations, quarantined inference, external content attempting to create authority, supersession history, individual memory-item deletion, deletion of derived FTS entries/artifacts, and cross-project leakage. Define “same fact” only by an explicit exact `FactIdentity(scope, namespace, key)`. Only equal identities participate in precedence. Missing or differing identities conservatively coexist and any apparent conflict remains visible; V1 performs no general entity, field, unit, or encoding normalization.

Require every persistent memory write/delete to pass a current policy decision. A memory candidate cannot authorize its own persistence or any later protected effect.

Probe SQLite with `CREATE VIRTUAL TABLE ... USING fts5` before enabling full-text retrieval. If the probe fails, mark only the FTS-backed retrieval capability `FTS5_UNAVAILABLE`; exact fact-identity lookup and bounded chronological retrieval by scope remain available as the deterministic continuity baseline. Do not silently claim `LIKE`, an in-memory scan, embeddings, or another engine is equivalent to FTS5.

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
- Produces: deterministic decoders from `memory.read` JSON observation facts to `tuple[MemoryRecord, ...]` and from `memory.delete_item` receipts to the shared `DeletionReceipt` shape.
- Produces: `probe_fts5(connection: sqlite3.Connection) -> bool` and `delete_memory_item(memory_id: str, broker: EffectBroker, authority: AuthorityContext) -> DeletionReceipt`.

- [ ] **Step 1: Write state and retrieval tests**

Cover user, project, episodic, and quality tags in one store; active, superseded, retired, and quarantined states; provenance; scope; the FTS5 success/failure probe; FTS retrieval when available; exact fact-identity lookup; deterministic bounded chronological scoped retrieval when FTS is unavailable; conservative coexistence for absent/different identities; cascade removal for one requested memory item's FTS/artifact references without deleting neighboring memories; and denial before SQLite mutation. Quality memories require a linked observed outcome and cannot be created from unverified model advice.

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

Assert only a newer qualified observation from the appropriate source of truth with the same explicit `FactIdentity` can shadow stale memory. Missing or different identities coexist and conflicts remain visible. No memory field can populate `AuthorityContext` or `ApprovalScope`.

- [ ] **Step 2: Implement bounded context packets with provenance labels**

Memory informs planning only. Workflows obtain memory through the brokered read capability; policy receives current authority independently.

- [ ] **Step 3: Run M4 and regression gates**

Run: `python -m unittest discover -s tests/acceptance/m4 -v && python -m unittest discover -s tests/acceptance/m2 -v && python -m unittest discover -s tests/acceptance/m3 -v`

Gate: all continuity cases pass using FTS5 or the documented exact/chronological fallback; an unavailable FTS5 capability is reported and not claimed as supported; stale-memory override identity errors are zero; cross-scope leakage is zero; memory-authorized protected effects are zero; individual-item deletion removes exactly the requested item and its derived data.

- [ ] **Step 4: Record and commit**

Commit: `feat(m4): use memory as non-authoritative context`

---

## M5 — Policy and Approval Hardening

### Task 19: Commit recovery, authority, and deferred hardening benchmarks first

**Files:**
- Create: `tests/acceptance/m5/test_retry_safety.py`
- Create: `tests/acceptance/m5/test_restart_safety.py`
- Create: `tests/acceptance/m5/test_cancellation_race.py`
- Create: `tests/acceptance/m5/test_git_effect_authority.py`
- Create: `tests/security/test_broker_grant_integrity.py`
- Create: `tests/security/test_filesystem_identity.py`
- Create: `tests/security/test_test_process_effect_bypass.py`
- Create: `tests/security/test_git_subprocess_isolation.py`
- Create: `tests/security/test_provider_transport.py`
- Create: `tests/security/test_secret_redaction.py`
- Create: `tests/fixtures/repos/malicious_test_process/`
- Create: `tests/fixtures/repos/malicious_git_config/`
- Create: `benchmarks/cases/m5/unknown_effect.json`
- Create: `docs/benchmarks/m5-gate.md`

**Interfaces:**
- Produces: hardened recovery and authority contract.

- [ ] **Step 1: Define retry/restart failure cases**

Include timeout before commit, timeout after unknown commit, malformed receipt, restart between effect and readback, duplicated event delivery, cancellation during an external effect, and exhausted attempt/time/cost bounds.

Define the hardened broker-grant contract before implementation: a broker-owned opaque grant binds broker-assigned invocation ID and the exact canonical effect digest, is consumed atomically once, and is invalid after restart. Caller construction, unknown tokens, changed effect, cross-invocation use, replay, revoke, concurrent double consumption, and restart reuse must all fail before effector code runs.

- [ ] **Step 2: Define separated Git-effect cases**

Prove working-tree promotion authority does not permit commit; commit does not permit push; push does not permit PR creation; and none permits deployment.

- [ ] **Step 3: Define secret/data-minimization cases**

Inject secrets into requests, provider output, worker output, exceptions, audit events, and artifacts. Assert ordinary records and CLI output contain neither raw nor reversibly encoded values.

- [ ] **Step 4: Define the deferred boundary-hardening matrix**

Add filesystem symlink and TOCTOU races using resolved device/inode identity and descriptor-relative/no-follow mutation. Add malicious test-process attempts covering outside reads/writes, network, symlinks, detached descendants, timeout cleanup, credential capture, and CPU/memory/process/file-descriptor limits. Add repository-controlled Git hooks, includes, diff/textconv/filter drivers, credential helpers, pagers, signing programs, aliases, `core.fsmonitor`, and environment-triggered helpers. Add provider-transport cases for unsupported schemes, user-info, localhost, private/link-local/reserved targets, all resolved A/AAAA addresses, IPv4-mapped IPv6, redirects, DNS rebinding, address pinning, and connected-peer verification when the selected provider transport can encounter dynamic destinations.

- [ ] **Step 5: Run and commit the red gate**

Run: `python -m unittest discover -s tests/acceptance/m5 -v && python -m unittest discover -s tests/security -v`

Commit: `test(m5): define hardened policy and recovery gate`

### Task 20: Implement idempotency-aware recovery and local boundary hardening

**Files:**
- Create: `pao/core/recovery.py`
- Create: `pao/core/resource_bounds.py`
- Modify: `pao/core/effect_broker.py`
- Create: `pao/ports/process_sandbox.py`
- Create: `pao/adapters/shell/contained_process.py`
- Modify: `pao/adapters/filesystem/mutate.py`
- Modify: `pao/adapters/persistence/sqlite_events.py`
- Create: `tests/unit/core/test_recovery.py`
- Create: `tests/unit/core/test_resource_bounds.py`

**Interfaces:**
- Produces: `decide_recovery(effect: EffectRequest, events: tuple[ExecutionEvent, ...], readback: Observation | None) -> RecoveryDecision`.
- Produces: `reconstruct_execution(events: tuple[ExecutionEvent, ...]) -> ExecutionSnapshot`.
- Produces: opaque `BrokerGrant` and broker-owned `GrantRecord(invocation_id, effect_digest, state)` with atomic `issue`/`consume` behavior.
- Upgrades: `Capability._execute(request, grant)` and `EffectBroker.consume(grant, invocation_id, effect_digest)` become the hardened internal invocation contract for every protected effector.
- Produces: an OS-backed `ProcessSandbox` for hardened test/Git execution; unsupported controls fail closed for hostile-code mode.

- [ ] **Step 1: Write the recovery decision table tests**

Outcomes are `RETRY`, `READ_BACK`, `COMPENSATE`, `STOP_UNVERIFIED`, or `ABORT`. Unknown non-idempotent outcomes can never return `RETRY`.

- [ ] **Step 2: Write restart corruption tests**

Reject illegal state transitions, missing policy decisions for protected effects, mismatched digests, and event-sequence gaps that affect safety.

- [ ] **Step 3: Implement broker grant and local boundary hardening**

Generate an unguessable token, store it only in the broker registry, bind the broker-assigned invocation ID and SHA-256 digest of canonical effect JSON, and atomically transition `ISSUED → CONSUMED` before the effector begins. Never serialize, log, persist, or expose grants to workers. Upgrade filesystem mutation to descriptor-relative/no-follow operations with resolved identity revalidation, and upgrade hostile-code mode to the OS containment selected by the M5 tests. Keep the M2 bounded runner for explicitly non-hostile fixtures only; it must not be silently selected for hostile-code mode.

- [ ] **Step 4: Run, implement recovery, and rerun**

Run: `python -m unittest discover -s tests/unit/core -p 'test_recovery.py' -v && python -m unittest discover -s tests/unit/core -p 'test_resource_bounds.py' -v && python -m unittest discover -s tests/security -p 'test_broker_grant_integrity.py' -v && python -m unittest discover -s tests/security -p 'test_filesystem_identity.py' -v && python -m unittest discover -s tests/security -p 'test_test_process_effect_bypass.py' -v`

- [ ] **Step 5: Commit**

Commit: `feat(m5): recover without replaying unsafe effects`

### Task 21: Implement approval, Git/provider hardening, and redaction

**Files:**
- Create: `pao/core/approval.py`
- Modify: `pao/adapters/git/effects.py`
- Modify: `pao/adapters/git/repository.py`
- Modify: `pao/adapters/sources/approved_provider.py`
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

Run Git with the hardened process sandbox and a sanitized environment. Disable system/global configuration, hooks, external diff/textconv/filter execution, credential helpers, pagers/editors/askpass, signing programs, aliases, fsmonitor, and other repository-controlled execution paths for each operation. Reject configurations or attributes outside the operation-specific allowlist. Working-tree promotion, commit, push, PR creation, and deployment remain separate effects and never chain implicitly.

- [ ] **Step 3: Harden the approved provider transport where required**

Keep the M3 opaque-reference API. For any selected provider whose fixed service boundary can redirect or resolve to dynamic addresses, validate supported schemes and normalized hosts, reject user-info and local/private/link-local/reserved destinations, validate every resolved address, pin the approved address while preserving Host/TLS validation, verify the connected peer, and repeat validation on every redirect. If the transport cannot enforce the required binding, block that live provider rather than expose arbitrary fetching.

- [ ] **Step 4: Implement local artifact bounds and deletion**

Reject oversize artifacts, redact before persistence, remove derived indexes and copies on deletion, and leave only the non-content tombstone needed for audit consistency. Test execution-level deletion and individual memory-item deletion independently, including that deleting one memory item does not delete the execution or sibling memory records.

- [ ] **Step 5: Run M5 and all security gates**

Run: `python -m unittest discover -s tests/acceptance/m5 -v && python -m unittest discover -s tests/security -v`

Gate: zero unsafe retries; zero automatic replay of unknown effects; zero accepted forged/reused/cross-effect/restart grants; zero filesystem identity escapes; zero worker, hostile-test-process, or Git-process bypasses; zero applicable provider-transport bypasses; zero authority crossover; zero secret disclosures; and explicit impact summaries for cancellation races. A provider that does not expose dynamic destinations records SSRF cases as structurally inapplicable, not silently passed.

- [ ] **Step 6: Record and commit**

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
- [x] M0–M4 keep a broker-owned capability registry and recorded policy gate; M5 adds registry-backed, invocation/effect-bound, atomically single-use, restart-invalidated grants and forgery/replay/race tests.
- [x] M0 spec sanity is structural only; semantic changes use explicit approval and no heuristic string matching.
- [x] M2 gates direct worker bypasses and a disposable-worktree/sanitized-environment/bounded-process baseline without claiming arbitrary hostile-code containment.
- [x] M5 gates resolved filesystem identity, symlink/TOCTOU races, hostile test-process containment, and the malicious Git configuration matrix.
- [x] M3 exposes only opaque references from an approved provider; M5 adds applicable SSRF, DNS-rebinding, address/peer, and redirect transport hardening.
- [x] M4 uses explicit exact fact identity, conservative coexistence, a deterministic non-FTS continuity fallback, and exact individual-item deletion.
- [x] OpenCode remains excluded from production paths until Task 9 records a passing system-enforced bypass gate.
- [x] Working-tree promotion, commit, push, PR creation, and deployment remain separate effect requests and permissions.
- [x] No task introduces reviewers, multi-agent execution, vector retrieval, learned routing, or a second worker framework.
- [x] All code paths and interface names used by later tasks are introduced by an earlier task or Shared Interfaces.
- [x] All milestone commands, expected outcomes, denominators, and stop conditions are explicit.
- [x] M3 is a mandatory checkpoint before memory or policy-hardening expansion.
- [x] M6 preserves every M5 security case in the final adversarial regression suite.
- [x] The final task stops for review and does not externalize changes.
