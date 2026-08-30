# Personal AI Operator M2 Corrective Implementation Plan

**Status:** Planning only; implementation and provider selection have not started

**Audit baseline:** `7e492c05b002f4334372fc47d3603263ee66f339`

**Repository:** `/Users/hanjeonghyun/ai/personal-ai-operator`

**Branch at audit:** `docs/initial-design-spec`

## 1. Goal

Correct the audited M2 release blockers without redesigning the approved Personal AI
Operator V1 or weakening its green M0/M1/M2 deterministic behavior. The correction
ends with a truthful state of **deterministic corrective gate green, provider unselected,
live trials pending**. Provider selection, live calls, M2 approval, and M3 remain later
reviewed steps.

This plan covers audit gaps G-01 through G-10. It also schedules the documentation-only
G-11 and G-13 corrections. G-12 remains deferred to M5. G-14 is handled as an explicit
quarantine/retention decision without selecting a provider.

Success means:

1. every required-path protected external effect is rejected before invocation unless
   trusted effect metadata proves zero paid cost and current authority/policy allows it;
2. a worker prepares or parses proposal data but never owns provider credentials,
   authority, policy, capability registration, or provider execution;
3. final `VERIFIED` requires both verified outcome criteria and proven participating
   critical hard constraints;
4. repository inspection and bounded context reads used by coding are brokered;
5. process output is bounded while it is produced, rather than after unbounded capture;
6. the trusted coding entrypoint owns worktree placement, authority/policy composition,
   capability registration, and the selected worker/provider configuration;
7. M2 audit events match the approved event contract and exclude protected raw data;
8. release documents distinguish deterministic fixture proof from pending live proof;
9. all current deterministic regressions remain green; and
10. work stops before selecting or calling any external provider.

## 2. Architecture

### 2.1 Preserved execution architecture

The correction preserves:

```text
trusted intent/composition
→ ExecutionSpec
→ structural sanity
→ broker-owned capability registry
→ policy decision
→ effect
→ current Observation
→ deterministic EvidenceDisposition
→ Evidence
→ outcome-criterion verification
→ hard-constraint verification
→ aggregate VerificationReport
→ ResultCard / CLI result
```

Success criteria and execution constraints remain separate concepts. Criteria answer
whether the requested outcome occurred. Hard constraints answer whether execution
remained within non-negotiable boundaries. Neither substitutes for the other.

### 2.2 Zero-paid effect eligibility

`ResourceCost.units`, `ResourceLimits.cost_units`, and
`ProjectPolicy.max_resource_units` retain their existing generic resource-budget
meaning. They are not reinterpreted as money.

Add the smallest trusted monetary eligibility classification to the effect description:

```python
class PaidCostClass(Enum):
    ZERO_PAID = "zero_paid"
    MAY_INCUR_PAID_COST = "may_incur_paid_cost"
    UNKNOWN = "unknown"
```

`EffectDescription.paid_cost_class` is produced by a broker-registered capability from
trusted adapter/configuration data, never copied from a `CapabilityRequest`, model
output, `WorkerProposal`, repository content, user-controlled payload, retrieved
external content, or provider response. It has **no implicit `ZERO_PAID` default**.
The representation may use an unresolved `None` at the construction boundary, but the
broker/policy view normalizes absent, malformed, unsupported, unresolved, or otherwise
untrusted classification to `UNKNOWN`. A future capability that forgets classification
therefore fails closed; it never inherits zero-paid eligibility.

Every protected capability that participates in a required V1 path must declare its
classification explicitly in trusted capability/adapter/registration code. Known local
capabilities are explicitly annotated `ZERO_PAID` at those trusted points because they
are local and non-billable. A request cannot narrow, replace, or override the trusted
classification.

Add `ProjectPolicy.require_zero_paid_cost: bool = False`. Existing M0/M1 callers retain
their current default behavior. Every normal required-V1 entrypoint constructs trusted
policy with this flag set to `True`. When it is true, policy denies
`MAY_INCUR_PAID_COST` and `UNKNOWN` before adapter invocation. Optional paid use, if it
is ever retained, requires a separate explicitly selected non-required execution path;
it cannot be default, fallback, or milestone evidence for the zero-paid V1 path.

There is no provider router. Provider/quota failure returns a conservative non-verified
result after one selected provider attempt; it cannot select a second provider or alter
billing.

### 2.3 Brokered provider boundary

Replace the current direct `ProposalSource.generate()` path with the already-approved
shape:

```text
trusted coding workflow
→ constrained worker builds bounded model request
→ EffectBroker invokes registered model.generate capability
→ RulePolicyGate evaluates exact prompt digest, provider account,
  sensitive disclosure, consequence, and PaidCostClass
→ selected provider adapter executes only after ALLOW
→ capability returns an Observation
→ constrained worker parses observation text as untrusted data
→ trusted core validates WorkerProposal into inert CodeChange values
```

The worker receives no credential, provider object, broker, authority, adapter,
filesystem handle, shell handle, Git handle, or capability registry. Credentials remain
inside an eventual provider adapter at its transport boundary and are absent from
context packets, proposals, evidence, events, exceptions, and normal CLI output.

The deterministic fixture provider is the only provider used during this corrective
implementation. It declares `ZERO_PAID`, performs no network call, and exists only to
prove the boundary. No external provider is selected by this plan.

### 2.4 Hard-constraint verification

Extend `Constraint` with the smallest explicit participation/proof model; do not add a
stable ID:

```python
class ConstraintParticipation(Enum):
    DESCRIPTIVE = "descriptive"
    CRITICAL_RUNTIME = "critical_runtime"

class ConstraintProofMechanism(Enum):
    DETERMINISTIC_ENFORCEMENT = "deterministic_enforcement"
    OBSERVATION = "observation"

@dataclass(frozen=True)
class Constraint:
    kind: ConstraintKind
    statement: str
    source: str
    participation: ConstraintParticipation = ConstraintParticipation.DESCRIPTIVE
    proof_mechanism: ConstraintProofMechanism | None = None
    observable_condition: ObservableCondition | None = None
    required_method: VerificationMethod = VerificationMethod.DETERMINISTIC
```

Legacy constraints retain `DESCRIPTIVE` and do not retroactively require runtime proof.
A participating constraint is exactly a `HARD + CRITICAL_RUNTIME` constraint. It must
declare one valid proof mechanism and a comparable condition. Structurally invalid
participating constraints are reported deterministically by spec sanity and can never
be treated as satisfied. Exact immutable constraint comparison continues to include the
whole value; no arbitrary constraint ID is added.

Introduce observation-derived constraint evidence/results that reference the exact
immutable `Constraint` value. Reuse the existing condition evaluator, evidence-method
strength, execution scope, freshness, provenance, and trust rules; do not allow
orchestration to assert `SATISFIED` directly.

Two proof mechanisms are allowed:

1. `DETERMINISTIC_ENFORCEMENT`: a trusted policy/structure prevented the prohibited
   effect before execution. Proof must be a current deterministic observation of the
   actual enforcement decision or a complete bounded execution-effect state. A policy
   configuration string, registry declaration, or intended prohibition alone is not
   proof. Examples are a recorded denial before an ineligible paid adapter invocation,
   or a complete execution-effect audit showing no registered, authorized, or executed
   promotion/commit/push/PR/deploy path.
2. `OBSERVATION`: the constraint's observable condition is compared with a qualified
   current observation using the existing condition-evidence bridge.

For either mechanism, qualified `SUPPORTS` may satisfy the constraint,
`CONTRADICTS` yields `VIOLATED`, and missing/inconclusive/incomparable/stale proof cannot
become `VERIFIED`. Worker, model, provider, repository, or retrieved-content assertions
alone cannot satisfy a participating constraint. A participating constraint with no
valid proof mechanism or condition prevents final verification.

Aggregation is:

```text
all required outcome criteria VERIFIED
AND every participating critical hard constraint is proven satisfied
AND no participating critical hard constraint is contradicted
→ final VERIFIED
```

A contradicted participating hard constraint yields `VIOLATED`. Missing, incomparable,
or inconclusive proof yields a conservative non-`VERIFIED` state under the existing
aggregation vocabulary; no new success wording is introduced. Success criteria remain
independently evaluated and are never replaced by constraint proof. Structural
`check_spec()` continues to detect exact immutable hard-constraint removal/change and
does not decide authority.

The M2 spec gains observable hard constraints for zero paid cost and absence of
promotion/commit/push/PR/deploy effects. Existing original-checkout evidence remains a
success criterion and is not duplicated merely for architectural symmetry.

### 2.5 Minimal repository capabilities

Do not generalize all filesystem access. Add only:

- a broker-owned `git.repository.inspect` capability around the existing deterministic
  inspection implementation; and
- a root-configured `filesystem.repository_context_read` capability that accepts only
  the trusted coding task's normalized allowlist, regular UTF-8 files, no symlink
  components, and the existing total context byte bound.

Both describe their exact effects before reading. Repository content remains untrusted
data. The workflow no longer calls `inspect_repository()` or `Path.read_text()` for
coding context outside these capabilities.

### 2.6 Real bounded-output process execution

Retain explicit argv, fixed cwd, isolated environment, process groups, wall timeout,
and descendant cleanup. Replace `communicate()`-then-slice with incremental pipe reads
that retain at most the combined configured byte limit. On overflow, mark
`output_truncated`, terminate the managed process group, drain only bounded cleanup
metadata, and return conservatively. Do not add network denial, filesystem sandboxing,
CPU/memory/process/file-descriptor limits, or detached-daemon containment; those remain
M5 work.

### 2.7 Trusted coding composition

Split the current internal execution object from the normal public entrypoint:

```text
run_verified_coding(goal, repository, allowed_paths, expected outcome,
                    trusted test profile, selected worker configuration)
→ canonicalize repository
→ allocate disposable destination under an Operator-owned temporary parent
→ construct zero-paid ProjectPolicy and exact current authority
→ register only the required capabilities
→ invoke internal coding execution
```

The CLI exposes only task intent and bounded user choices. It does not accept a
worktree destination, raw `AuthorityContext`, `ProjectPolicy`, provider object,
capability registry, credential, arbitrary command, promotion option, or later Git
effect. A narrow internal test seam may accept prebuilt trusted fixtures, but it is not
the normal public/CLI path and cannot be mistaken for user authority.

### 2.8 OpenAI adapter quarantine

This corrective phase does not select an OpenAI or other external provider. It removes
the direct proposal-source seam from the required workflow and adds a reachability test
proving the OpenAI adapter is not imported, constructed, selected, or used by normal
composition or fallback.

After deterministic correction, a separate review chooses one of:

1. keep the adapter quarantined and unreachable;
2. adapt it later behind the brokered capability as an explicitly optional integration;
3. remove it if retention has no justified value.

None of these choices may make it required, default, fallback, or acceptable evidence
for the zero-paid V1 gate.

## 3. Global Constraints

- **REQUIRED V1 PAID COST = 0.**
- Required V1 workflows must not require paid APIs, credits, subscriptions, or enabled
  paid billing.
- No automatic paid fallback is permitted.
- No automatic billing upgrade is permitted.
- Missing provider configuration, unavailable free provider, exhausted free quota, or
  unknown paid-cost eligibility fails closed with a truthful non-verified result.
- There is no implicit `ZERO_PAID` default. Every required-path protected capability
  declares trusted monetary eligibility explicitly; absent, malformed, unresolved,
  unsupported, or untrusted classification is `UNKNOWN` and is denied before adapter
  invocation when `ProjectPolicy.require_zero_paid_cost` is true.
- Monetary eligibility originates only in trusted capability/adapter/registration code.
  Requests, workers, models, providers, repository content, user-controlled payloads,
  and retrieved external content cannot set or override it.
- Policy must be recorded before every protected external effect.
- Worker/model/provider output is untrusted data, never authority.
- Fixture/mock proof cannot satisfy a required live gate.
- M3 cannot start before M2 receives explicit approval after its required live gate.
- M5-owned grant, replay/race/restart, adversarial TOCTOU, hostile-process, malicious
  Git-configuration, generalized provider-transport, and generalized secret-redaction
  hardening remain deferred.
- No promotion, user-working-tree application, commit, push, PR, or deploy capability is
  added.
- Preserve existing deterministic behavior unless a corrective failing test proves a
  change is required.
- Every eventual runtime commit follows focused test → observed expected RED → minimum
  implementation → focused GREEN → relevant regression → `git diff --check` → coherent
  green commit. No intentionally failing standalone test commit is created.
- Use `python3` in every command; do not add or require a `python` alias.
- One selected provider attempt, zero automatic fallback, zero automatic replans for the
  M2 baseline.
- No provider selection or live provider call occurs during this corrective phase.
- No provider credential enters a context packet, proposal, normal evidence, audit
  event, artifact metadata, or CLI result.
- Do not add a skill registry, workflow marketplace, MCP gateway platform, knowledge
  graph, multi-agent orchestration, model router, learned routing, vector database, or
  automatic skill evolution.

## 4. Exact File Map

### 4.1 Files definitely modified by the corrective implementation

| Area | Files |
|---|---|
| Canonical requirements | `docs/superpowers/specs/2026-08-27-personal-ai-operator-design.md`, `docs/architecture/CORE_INVARIANTS_AND_POLICIES.md` |
| Approved implementation contract | `docs/superpowers/plans/2026-08-27-personal-ai-operator-v1.md` |
| Release truth | `docs/benchmarks/m2-gate.md`, `docs/benchmarks/m1-gate.md`, `README.md` |
| Effect/policy | `pao/domain/effect.py`, `pao/domain/authority.py`, `pao/core/policy.py`, `pao/adapters/filesystem/observe.py`, `pao/adapters/filesystem/mutate.py`, `pao/adapters/git/worktree.py`, `pao/adapters/git/diff.py`, `pao/adapters/shell/test_runner.py`, `tests/unit/core/test_policy.py` |
| Hard constraints | `pao/domain/criteria.py`, `pao/domain/evidence.py`, `pao/core/condition_evaluator.py`, `pao/core/verification.py`, `pao/core/result_presenter.py`, `pao/core/spec_sanity.py`, `tests/unit/core/test_condition_evaluator.py`, `tests/unit/core/test_verification.py`, `tests/unit/core/test_result_presenter.py`, `tests/unit/core/test_spec_sanity.py`, `tests/acceptance/m0/test_spec_sanity.py` |
| Provider boundary | `pao/adapters/worker/constrained.py`, `pao/workflows/coding.py`, `tests/unit/adapters/test_constrained_worker.py`, `tests/unit/workflows/test_coding.py` |
| Repository boundary | `pao/adapters/git/repository.py`, `pao/workflows/coding.py`, `tests/unit/adapters/test_git_repository.py`, `tests/unit/workflows/test_coding.py` |
| Output bound | `pao/adapters/shell/bounded_process.py`, `tests/unit/adapters/test_bounded_process.py` |
| Trusted entrypoint/CLI | `pao/workflows/coding.py`, `pao/cli.py`, `tests/unit/workflows/test_coding.py`, `tests/unit/test_cli.py` |
| Audit contract | `pao/workflows/coding.py`, `tests/unit/workflows/test_coding.py` |
| Acceptance/security | `tests/acceptance/m2/test_verified_coding.py`, `tests/acceptance/m2/test_failure_results.py`, `tests/acceptance/m2/test_false_completion.py`, `tests/security/test_worker_effect_bypass.py` |

### 4.2 New files planned

| File | Justification |
|---|---|
| `pao/ports/model_provider.py` | Narrow provider-generation port already approved by the current M2 plan |
| `pao/adapters/model/capability.py` | Broker-owned `model.generate` effect boundary |
| `pao/adapters/model/fixture.py` | Zero-network deterministic fixture provider |
| `pao/adapters/filesystem/repository_read.py` | Bounded broker-owned repository-context read only |
| `tests/unit/adapters/test_model_capability.py` | Provider policy/order/cost/credential boundary |
| `tests/unit/adapters/test_repository_read.py` | Bounded context and symlink/root cases |
| `tests/acceptance/m2/test_zero_paid_required_path.py` | Required-path paid-cost/fallback/billing contract |

### 4.3 Files that may change after focused evidence

| File | Decision condition |
|---|---|
| `pao/adapters/model/openai_responses.py` | Change only if later retained behind the brokered optional boundary; otherwise quarantine unchanged or remove in a separately reviewed commit |
| `tests/unit/adapters/test_openai_proposal_source.py` | Change only with the reviewed OpenAI retention/removal choice |
| `docs/evaluation/EVALUATION_AND_BENCHMARK_PLAN.md` | Update if the canonical benchmark definition is kept there as well as the M2 gate |
| `docs/product/PRODUCT_BRIEF.md`, `docs/product/V1_SCOPE_AND_MILESTONES.md` | Update only if they make conflicting cost/release claims after the canonical correction |
| `docs/adr/0001-worker-runtime-gate.md` | Add a clarification only if needed to distinguish constrained worker selection from external provider selection |

### 4.4 Components explicitly preserved

- M0 structural finding codes and authorization responsibility boundary.
- Existing evidence traceability, trust-class, and contradiction precedence rules.
- Existing result wording for completed/partial/unverified/violated results, extended only
  to name hard-constraint uncertainty accurately.
- `EffectBroker`'s trusted registry and policy-before-`_execute` ordering.
- M1 exact grant matching, controlled writer, scope checks, atomic replacement, mode
  preservation, and readback verification.
- SQLite append-only triggers, contiguous sequencing, and snapshot tables.
- `WorkerProposal` fixed schema and trusted `validate_proposal()` reconstruction.
- Disposable worktrees, targeted/regression commands, diff-scope evidence, final
  readback, original-checkout comparison, and conservative cleanup.
- ADR result `REJECT_OPENCODE_USE_CONSTRAINED_WORKER`.
- Absence of promotion/commit/push/PR/deploy capabilities.

## 5. Exact Task Decomposition

Every runtime task uses a vertical red-to-green loop at the stated public seam:

```text
write focused corrective test
→ run it and record expected RED reason
→ implement only the owned minimum correction
→ rerun focused tests to GREEN
→ run named regressions
→ git diff --check
→ commit test and implementation together in a coherent green commit
```

Tests use fixture adapters at external boundaries and avoid mocking internal
collaborators. No standalone intentionally failing test commit is created. The
execution report still records every observed red result before its implementation.

### Task C1 — Correct the normative zero-paid and release contracts

**Gaps:** G-01, documentation portion of G-02, G-05, G-11, G-13.

**Files:**

- Modify canonical design, core invariants, approved implementation plan, M2 gate, M1
  gate, and README listed in section 4.1.
- Modify evaluation/product documents only if the focused contradiction scan proves
  they conflict.

**Pre-change failure:** The design final definition has no zero-paid invariant; generic
provider fallback is unrestricted; M2 is marked `GATE_GREEN` despite fixture-only
trials; M1 reports 12 rather than 13; README/design status is stale; one M3 command uses
`python`.

**Minimal change:**

- Make zero paid cost normative for required V1 paths.
- State that paid/unknown providers are ineligible for the required path.
- Forbid automatic paid fallback and billing upgrades.
- Make free-provider/quota failure conservative.
- Replace generic fallback language with no automatic fallback in the M2 baseline. Any
  future separately reviewed fallback design would still have to prove independent
  eligibility under the same current constraints and authority; this plan adds no
  provider router or fallback path.
- Mark M2 `DETERMINISTIC_GREEN — CORRECTIVE WORK AND LIVE GATE PENDING`.
- Correct M1 to 13/13, stale statuses, and `python3` wording.
- Do not claim any live result.

**Focused verification:**

```bash
rg -n "paid|billing|fallback|GATE_|13/13|python3" \
  README.md docs/superpowers/specs docs/superpowers/plans docs/benchmarks \
  docs/architecture docs/evaluation docs/product
git diff --check
```

**Regression risks:** Accidentally making optional paid use impossible in a separately
authorized non-required path; implying live validation; moving M5 hardening forward.

**Commit boundary:** `docs: establish zero-paid V1 corrective contract`

### Task C2 — Enforce trusted zero-paid eligibility

**Gaps:** Runtime/test portions of G-01 and G-02.

**Files:** `pao/domain/effect.py`, `pao/domain/authority.py`, `pao/core/policy.py`,
existing local capabilities that construct `EffectDescription`, and focused policy/
acceptance tests.

**Test-first behaviors owned by C2:**

1. explicit `MAY_INCUR_PAID_COST` is denied before provider invocation;
2. explicit `UNKNOWN` is denied before provider invocation;
3. a newly registered protected capability with absent trusted classification is
   normalized to `UNKNOWN` and denied before invocation;
4. malformed/untrusted classification is normalized to `UNKNOWN` and denied;
5. explicit trusted `ZERO_PAID` plus otherwise valid authority/policy may proceed;
6. a request payload cannot set, narrow, or override trusted classification;
7. unavailable/exhausted zero-paid provider cannot invoke a second provider;
8. normal required composition exposes no billing-upgrade or paid-fallback route.

**Expected RED before implementation:** `EffectDescription` and policy have no monetary
classification, missing classification is not converted to a recorded fail-closed
decision, and no negative contract forbids fallback/billing routes.

**Minimal change:** Add `PaidCostClass`, an unresolved `None` construction boundary
(never a `ZERO_PAID` default), and
`require_zero_paid_cost`; explicitly annotate every known local capability
`ZERO_PAID`; normalize absent/malformed/unsupported/untrusted classification to
`UNKNOWN`; deny paid/unknown effects before invocation when the trusted policy flag is
true. Do not add a provider registry/router or monetary accounting framework.

**Focused verification:**

```bash
python3 -m unittest discover -s tests/unit/core -p 'test_policy.py' -v
python3 -m unittest discover -s tests/acceptance/m2 -p 'test_zero_paid_required_path.py' -v
python3 -m unittest discover -s tests/acceptance/m0 -v
python3 -m unittest discover -s tests/acceptance/m1 -v
```

**Regression risks:** Changing M0/M1 default policy outcomes; trusting request-supplied
cost claims; treating resource units as money; or allowing an omitted field to inherit
`ZERO_PAID`.

**Green commit boundary:** tests and implementation together as
`feat(policy): fail closed on nonzero-or-unresolved paid cost`

### Task C3 — Enforce participating critical hard constraints

**Gaps:** G-09.

**Files:** hard-constraint files listed in section 4.1, `pao/workflows/coding.py`, and
focused core/M2 tests.

**Pre-change failure:** `verify(spec, evidence)` ignores `spec.constraints`, so verified
criteria can produce final `VERIFIED` despite a contradicted hard constraint.

**Test-first behaviors owned by C3:**

1. participating critical observable hard constraint plus qualified `SUPPORTS` may
   pass the constraint gate;
2. participating critical observable constraint plus qualified `CONTRADICTS` yields
   `VIOLATED`;
3. participating critical observable constraint with missing evidence is not verified;
4. participating critical deterministic-enforcement constraint plus current qualifying
   enforcement evidence may pass;
5. participating critical constraint with neither valid enforcement nor observable
   proof is not verified and is structurally reported where provable;
6. worker/model/provider assertion alone cannot satisfy a constraint;
7. stale, wrong-scope, or incomparable proof cannot satisfy a current constraint;
8. a legacy execution with no participating critical runtime constraints preserves
   existing M0/M1 behavior; and
9. success criteria remain independently evaluated and cannot be replaced by constraint
   proof.

**Expected RED before implementation:** `verify()` ignores all constraints, the domain
cannot distinguish descriptive from participating constraints or their proof mechanism,
and no constraint evidence/result exists.

**Minimal change:** Add the participation and proof-mechanism fields described in
section 2.4; add separate observation-derived constraint evidence/results; aggregate
criteria and participating constraints without merging their types. Deterministic
enforcement evidence must come from a current recorded policy decision or complete
bounded execution-effect observation, not configuration text. Add M2 enforcement
observations for zero paid cost and absence of promotion/commit/push/PR/deploy paths.

**Focused verification:**

```bash
python3 -m unittest discover -s tests/unit/core -p 'test_condition_evaluator.py' -v
python3 -m unittest discover -s tests/unit/core -p 'test_verification.py' -v
python3 -m unittest discover -s tests/unit/core -p 'test_result_presenter.py' -v
python3 -m unittest discover -s tests/acceptance/m0 -v
python3 -m unittest discover -s tests/acceptance/m2 -p 'test_false_completion.py' -v
```

**Regression risks:** Breaking exact immutable constraint comparison; treating missing
constraint proof as satisfied; weakening existing criterion contradiction rules;
changing M0/M1 results where no hard constraint exists.

**Green commit boundary:** tests and implementation together as
`feat(core): prove participating hard constraints before verification`

### Task C4 — Replace direct proposal generation with a brokered model capability

**Gaps:** G-03 and corrective quarantine portion of G-14.

**Files:** new model port/capability/fixture files; constrained worker; coding workflow;
model, worker, workflow, acceptance, and security tests.

**Pre-change failure:** `ConstrainedCodingWorker` owns a `ProposalSource` and calls
`generate()` directly; injected sources can access host/network state outside policy.

**Test-first behaviors owned by C4:** direct source transport is absent from the worker;
policy is recorded before provider execution; provider observation cannot add authority;
malformed/timeout/unavailable output remains conservative; deterministic provider
observations are explicitly fixture-classified and cannot count as live selected-worker
evidence; and OpenAI is unreachable from normal/default/fallback composition.

**Minimal change:**

- Make the worker build a bounded capability request and parse a returned observation.
- Make the trusted workflow register and invoke `model.generate` through
  `EffectBroker`.
- Use only the zero-network fixture provider in deterministic tests.
- Bind prompt digest, provider account, disclosure consequence, sensitive-data flag,
  and paid-cost class in the capability description.
- Map denial, approval-required, unavailable, timeout, malformed envelope, and malformed
  proposal conservatively.
- Remove no OpenAI file in this task; prove it is unreachable from normal composition.

**Focused verification:**

```bash
python3 -m unittest discover -s tests/unit/adapters -p 'test_model_capability.py' -v
python3 -m unittest discover -s tests/unit/adapters -p 'test_constrained_worker.py' -v
python3 -m unittest discover -s tests/unit/core -p 'test_change_proposal.py' -v
python3 -m unittest discover -s tests/acceptance/m2 -p 'test_zero_paid_required_path.py' -v
python3 -m unittest discover -s tests/security -p 'test_worker_effect_bypass.py' -v
```

**Regression risks:** Forwarding the worker's request object directly; credentials in
observations/events; fixture auto-policy accidentally authorizing remote providers;
adding fallback routing.

**Green commit boundary:** tests and implementation together as
`fix(m2): broker model proposal generation`

### Task C5 — Broker repository inspection and bounded context reads

**Gaps:** G-04.

**Files:** existing repository module, new repository-read capability, coding workflow,
and focused adapter/workflow/security tests.

**Pre-change failure:** `run_coding()` calls `inspect_repository()` directly and context
assembly calls `Path.read_text()` directly.

**Test-first behaviors owned by C5:** denied inspection performs no Git inspection;
denied context read performs no file access; allowed observations retain current
fingerprints/content bounds; symlink/out-of-root/oversize context is rejected.

**Minimal change:** Wrap existing inspection logic in a capability with exact trusted
root and separately policy-gated before/after observations. Add the single bounded
context-read capability described in section 2.5. Preserve the existing deterministic
repository algorithms and proposal context format.

**Focused verification:**

```bash
python3 -m unittest discover -s tests/unit/adapters -p 'test_git_repository.py' -v
python3 -m unittest discover -s tests/unit/adapters -p 'test_repository_read.py' -v
python3 -m unittest discover -s tests/unit/workflows -p 'test_coding.py' -v
python3 -m unittest discover -s tests/acceptance/m2 -p 'test_repository_preconditions.py' -v
python3 -m unittest discover -s tests/security -p 'test_worker_effect_bypass.py' -v
```

**Regression risks:** General filesystem abstraction growth; observing before policy;
losing source fingerprint comparison; widening context paths or bytes.

**Green commit boundary:** tests and implementation together as
`fix(m2): broker repository observations and context reads`

### Task C6 — Enforce the output bound during process execution

**Gaps:** G-07.

**Files:** `pao/adapters/shell/bounded_process.py`, focused process/test-runner/workflow
tests.

**Pre-change failure:** A process may emit arbitrarily large output into memory before
post-process slicing.

**Test-first behaviors owned by C6:** retained combined output never exceeds the bound;
overflow is explicit; overflow terminates the managed process group; timeout behavior
remains distinct; and the workflow maps overflow conservatively.

**Minimal change:** Incrementally read both pipes under one combined byte budget;
terminate the managed process group immediately on overflow; retain bounded output and
explicit truncation/termination facts. Preserve current timeout behavior and do not add
M5 containment.

**Focused verification:**

```bash
python3 -m unittest discover -s tests/unit/adapters -p 'test_bounded_process.py' -v
python3 -m unittest discover -s tests/unit/adapters -p 'test_test_runner.py' -v
python3 -m unittest discover -s tests/acceptance/m2 -p 'test_failure_results.py' -v
```

**Regression risks:** Pipe deadlock, losing stderr/stdout combined ordering semantics,
leaving descendants, confusing timeout with output overflow.

**Green commit boundary:** tests and implementation together as
`fix(m2): enforce process output bound while running`

### Task C7 — Add trusted coding composition and minimal CLI entrypoint

**Gaps:** G-06 and G-08.

**Files:** coding workflow, CLI, workflow/CLI/acceptance/security tests.

**Pre-change failure:** The public execution object accepts worktree destination,
authority/project policy, provider/worker internals, and raw command definitions; CLI
only renders an already-created result.

**Test-first behaviors owned by C7:** the normal entrypoint owns canonical repository,
temporary worktree, policy, authority, capability registration, and selected fixture
worker configuration; its public signature accepts none of the forbidden execution
internals; and no promotion/commit/push/PR/deploy control appears.

**Minimal change:** Add the trusted normal entrypoint described in section 2.7. Allocate
the disposable path internally, construct zero-paid policy and exact grants internally,
register the fixed capability set internally, and expose one fixed Python-unittest
profile through the CLI. Keep a narrow internal fixture seam only where tests need
controlled failures.

**Focused verification:**

```bash
python3 -m unittest discover -s tests/unit -p 'test_cli.py' -v
python3 -m unittest discover -s tests/unit/workflows -p 'test_coding.py' -v
python3 -m unittest discover -s tests/acceptance/m2 -p 'test_verified_coding.py' -v
python3 -m unittest discover -s tests/security -p 'test_worker_effect_bypass.py' -v
```

**Regression risks:** CLI becoming an authority-laundering seam; caller-selected
temporary paths; exposing arbitrary shell/provider configuration; pre-implementing
later Git effects.

**Green commit boundary:** tests and implementation together as
`feat(m2): add trusted zero-paid coding entrypoint`

### Task C8 — Align M2 audit events with the approved contract

**Gaps:** G-10.

**Files:** coding workflow, workflow tests, and M2 gate documentation.

**Pre-change failure:** Current events use names such as `coding.started`,
`working_state.prepared`, `worker.completed`, and generic `evidence.recorded`, while the
approved Task 12 contract requires the bounded repository/worktree/worker/change/test/
diff/original/verification/cleanup event set and selected-worker metadata.

**Test-first behaviors owned by C8:** reconstructed events have only approved names and
bounded fields in exact order; policy references precede effects; provider ID/version
and attempt metadata is present only where required; raw source/replacement/prompt/diff/
stdout/stderr, credentials, and private reasoning are absent; final snapshot matches.

**Minimal change:** Emit only the approved M2 event vocabulary, with contiguous
sequence, digests/references rather than raw prompt/code/diff/stdout, policy references
for protected effects, fixture provider ID/version and attempt number, and final
snapshot matching the result. Reuse the existing event store without migration.

**Focused verification:**

```bash
python3 -m unittest discover -s tests/unit/workflows -p 'test_coding.py' -v
python3 -m unittest discover -s tests/unit/adapters -p 'test_sqlite_events.py' -v
python3 -m unittest discover -s tests/acceptance/m2 -p 'test_verified_coding.py' -v
```

**Regression risks:** Persisting prompt/replacement/raw output; breaking contiguous
history; inventing a second audit schema; claiming restart recovery.

**Green commit boundary:** tests and implementation together as
`fix(m2): align coding audit with release contract`

### Task C9 — Run the deterministic corrective gate and record truthful status

**Gaps:** Final deterministic evidence for G-01 through G-10; G-05 release truth.

**Files:** `docs/benchmarks/m2-gate.md` only after all commands run; README only if its
status changed since C1.

**Pre-change failure:** There is no recorded all-suite result for the corrected
contracts, and fixture proof is mislabeled as milestone completion.

**Test-first ownership check:** before the final run, confirm all 15 named corrective
acceptance behaviors (the original 14 plus missing-classification fail-closed coverage)
are independently executing tests owned by C2-C8 and are green in their owning commits.
The more granular focused subcases listed under those tasks may produce additional test
methods and do not reduce that acceptance set. C9 adds no new runtime behavior and
cannot repair a red test by weakening its contract.

**Minimal change:** Run the complete gate below, record exact counts/versions/commit,
state that only the fixture provider was used, and set status to
`DETERMINISTIC_CORRECTIVE_GREEN — PROVIDER UNSELECTED — LIVE TRIALS PENDING` only if
every deterministic command passes. Do not mark M2 approved or begin provider work.

**Focused/full verification:** use section 7 exactly.

**Regression risks:** Conflating fixture and live evidence; silently excluding new
tests; changing denominator after results; claiming provider eligibility without a live
provider selection review.

**Green commit boundary:** deterministic suites are already green; commit only the
truthful result record as `docs(m2): record deterministic corrective gate`

## 6. Test-First Contract Summary

The confirmed public seams for this plan are:

| Seam | Behavioral proof |
|---|---|
| `RulePolicyGate.decide` through `EffectBroker.invoke` | explicit paid/unknown and absent/malformed classifications are denied before adapter; trusted zero-paid exact effect may proceed; request cannot override classification |
| `verify` / result presenter | criteria alone cannot verify when a participating critical constraint is unsupported or contradicted; descriptive legacy constraints do not alter M0/M1 |
| model capability through coding workflow | policy precedes provider; returned observation is parsed as untrusted proposal data |
| repository capabilities through coding workflow | no repository/context access before policy; bounded current observations preserved |
| `BoundedProcessRunner.run` | live retained bytes stay bounded; overflow terminates group and is explicit |
| trusted coding entrypoint/CLI | caller supplies task intent, not authority/worktree/provider/capabilities |
| `SqliteEventStore.load` and final snapshot | approved ordered audit reconstructed without raw protected data |
| M2 gate document | deterministic and live evidence are separately labeled |

Tests must not assert private method calls. Recording fixture capabilities are permitted
only at system boundaries to prove whether an adapter/provider was invoked.

## 7. Full Deterministic Regression Gate

Run from repository root using Python 3.14.6 or record the actual replacement version:

```bash
python3 -m unittest discover -s tests/acceptance/m0 -v
python3 -m unittest discover -s tests/acceptance/m1 -v
python3 -m unittest discover -s tests/acceptance/m2 -v
python3 -m unittest discover -s tests/security -p 'test_worker_effect_bypass.py' -v
python3 -m unittest discover -s tests/unit/core -v
python3 -m unittest discover -s tests/unit/adapters -v
python3 -m unittest discover -s tests/unit/workflows -v
python3 -m unittest discover -s tests/unit -p 'test_cli.py' -v
python3 -m compileall -q pao tests
git diff --check
git status --short
```

Gate conditions:

- every discovered test executes with zero failure, error, or unexpected skip;
- existing M0 21 and M1 13 acceptance checks remain green;
- all pre-existing 31 M2 acceptance and five security checks remain green;
- all new corrective checks execute and their final denominator is recorded;
- paid/unknown provider invocations on the required path are zero;
- automatic fallback and billing-upgrade invocations are zero;
- every protected provider/repository/file/test/Git effect has a prior policy decision;
- false completions, original-checkout mutations, denied adapter invocations, and
  cleanup failures are zero in eligible success trials;
- fixture-only trials are labeled fixture-only;
- no live/provider-capability claim is made;
- working tree is clean after the final gate commit.

## 8. Planned Commit Sequence

1. `docs: establish zero-paid V1 corrective contract`
2. `feat(policy): fail closed on nonzero-or-unresolved paid cost`
3. `feat(core): prove participating hard constraints before verification`
4. `fix(m2): broker model proposal generation`
5. `fix(m2): broker repository observations and context reads`
6. `fix(m2): enforce process output bound while running`
7. `feat(m2): add trusted zero-paid coding entrypoint`
8. `fix(m2): align coding audit with release contract`
9. `docs(m2): record deterministic corrective gate`

Commits 2-8 each contain their focused tests and minimum implementation together and
end green. Their execution reports record the preceding expected red result. There is
no intentionally failing standalone commit. Each commit is independently reviewable
and leaves unrelated working components untouched. No provider-selection or live-trial
commit belongs to this sequence.

## 9. Gap-to-Task Mapping

| Gap | Planned tasks |
|---|---|
| G-01 zero-paid architecture gap | C1, C2, C3, C9 |
| G-02 plan/test/release gap | C1, C2, C9 |
| G-03 direct provider boundary defect | C4, C9 |
| G-04 repository/context boundary defect | C5, C9 |
| G-05 false M2 green status | C1, C4, C9 |
| G-06 missing coding CLI | C7, C9 |
| G-07 post-hoc output bound | C6, C9 |
| G-08 caller-controlled composition | C7, C9 |
| G-09 hard constraints ignored | C3, C9 |
| G-10 audit-contract mismatch | C8, C9 |

### 9.1 Per-gap execution matrix

| Gap | Exact implementation/docs files | Exact test files | Expected red behavior | Minimal correction | Focused command | Principal regression risk | Commit boundary |
|---|---|---|---|---|---|---|---|
| G-01 | design spec; core invariants; approved plan; `pao/domain/effect.py`; `pao/domain/authority.py`; `pao/core/policy.py`; local capability files enumerated in section 4.1 | `tests/unit/core/test_policy.py`; `tests/acceptance/m2/test_zero_paid_required_path.py` | Paid, explicit unknown, absent, and malformed eligibility cannot be safely distinguished from zero-paid | Normative invariant plus trusted classification, fail-closed normalization to `UNKNOWN`, and policy denial | C1 and C2 commands | Reinterpreting generic resource units, implicit zero default, or changing M0/M1 defaults | C1, C2 |
| G-02 | approved plan; M2 gate; `pao/core/policy.py` | `tests/acceptance/m2/test_zero_paid_required_path.py`; `tests/acceptance/m2/test_failure_results.py` | No paid-selection/fallback/billing/quota negative contract | Add test-first required-path cases and fail-closed single-provider policy | C2 command | Accidentally implementing a router or treating fixtures as live | C2 |
| G-03 | `pao/adapters/worker/constrained.py`; `pao/workflows/coding.py`; new model port/capability/fixture | `tests/unit/adapters/test_constrained_worker.py`; new `test_model_capability.py`; zero-paid acceptance; worker-bypass security | Worker directly invokes `ProposalSource.generate()` without policy | Worker builds/parses only; broker invokes fixture model capability; fixture cannot count as live | C4 command | Forwarding untrusted request/credentials or auto-authorizing remote use | C4 |
| G-04 | `pao/adapters/git/repository.py`; new `pao/adapters/filesystem/repository_read.py`; `pao/workflows/coding.py` | `test_git_repository.py`; new `test_repository_read.py`; `test_coding.py`; repository-precondition acceptance; security | Direct inspection/read occurs even if no policy decision exists | Wrap existing algorithms in two narrow brokered capabilities | C5 command | General filesystem rewrite or loss of source fingerprint | C5 |
| G-05 | M2 gate; README | fixture-classification/provider-boundary acceptance plus existing M2 gate denominator | Fixture B trials are labeled gate-green/live-capable | Separate deterministic green from live pending and keep M2 unapproved | C1, C4, C9 commands | Claiming release from fixture evidence | C1, C9 |
| G-06 | `pao/workflows/coding.py`; `pao/cli.py` | `tests/unit/workflows/test_coding.py`; `tests/unit/test_cli.py`; verified-coding acceptance | No normal coding CLI/entrypoint exists | Add one fixed trusted coding command and preserve renderer | C7 command | Exposing raw commands/provider/authority controls | C7 |
| G-07 | `pao/adapters/shell/bounded_process.py` | `tests/unit/adapters/test_bounded_process.py`; `test_test_runner.py`; M2 failure acceptance | Large output is collected before truncation | Incremental bounded reads and process-group termination on overflow | C6 command | Deadlock, descendants, or conflated timeout/overflow | C6 |
| G-08 | `pao/workflows/coding.py`; `pao/cli.py` | coding workflow/CLI tests and worker-bypass security | Caller supplies worktree, authority, policy, provider/worker internals | Trusted entrypoint allocates and composes them internally | C7 command | Authority laundering or caller-selected destructive path | C7 |
| G-09 | `pao/domain/criteria.py`; `pao/domain/evidence.py`; condition evaluator; verification; presenter; spec sanity; coding workflow | condition, verification, presenter, spec-sanity, M0 regression, M2 false-completion tests | Verification cannot distinguish descriptive constraints, deterministic enforcement, observable proof, or invalid participating constraints | Explicit participation/proof mechanism plus separate current constraint evidence/results and aggregate gate | C3 command | Collapsing criteria/constraints, configuration-as-proof, or breaking immutable comparison | C3 |
| G-10 | `pao/workflows/coding.py`; M2 gate | `tests/unit/workflows/test_coding.py`; `test_sqlite_events.py`; verified-coding acceptance | Event vocabulary/fields omit or differ from Task 12 contract | Emit only approved bounded events using existing store | C8 command | Raw data persistence or second audit schema | C8 |

## 10. Self-Review

### Against the current canonical architecture

- Preserves evidence before completion, policy before protected effect, current
  observation over assertions, no authority laundering, and conservative uncertainty.
- Makes the current zero-paid user constraint higher priority than provider defaults.
- Does not pre-approve OpenCode or any external provider.
- Keeps success criteria and hard constraints distinct.
- Remaining contradiction to resolve in C1: the current design's unrestricted generic
  provider fallback conflicts with zero-paid required-path eligibility.

### Against the current approved implementation plan

- Restores the plan's brokered `model.generate`, brokered repository reads, trusted CLI
  composition, streaming output bound, exact audit vocabulary, and live-gate truth.
- Retains Task 8's 31 + 5 deterministic contract and adds reviewed corrective tests
  rather than weakening existing tests.
- Does not move M5 hostile-process, grant, TOCTOU, malicious-Git, transport, or generalized
  redaction requirements into M2.
- Remaining plan correction for C1: replace `python` with `python3` in the M3 command.

### Against the Recovery Audit Outcome

- G-01 through G-10 each have exact files, red behavior, minimal implementation,
  focused command, regression risk, and commit boundary.
- G-11 and G-13 are included as documentation corrections.
- G-12 remains M5-owned.
- G-14 remains a reviewed quarantine/retention/removal decision; sunk cost is not a
  criterion.

### Against committed M0/M1/M2 contracts

- M0 structural validation remains deterministic and authority-free.
- M0 evidence trust/condition rules and result wording remain the base aggregation.
- M1 policy, scope, mutation, readback, and persistence behavior remains intact.
- M2 proposal confinement, worktree isolation baseline, independent tests/diff/readback,
  original comparison, cleanup handling, and absence of later Git effects remain intact.
- New tests observe public policy/capability/workflow/result/audit seams and use fixtures
  only at external boundaries.

### Against the three required plan corrections

- C2-C8 each require focused tests to be written and run RED for the expected reason
  before minimum implementation, then GREEN plus named regressions before one coherent
  test-and-implementation commit. There is no standalone failing-test commit.
- All 14 previously planned named corrective acceptance behaviors remain owned by
  C2-C8. The new missing-classification case is an additional fifteenth acceptance
  behavior, and C9 verifies that all 15 independently execute; granular focused
  subcases may increase the actual test-method count.
- Monetary eligibility has no implicit zero-paid default. Missing, malformed,
  unresolved, unsupported, or untrusted classification normalizes to `UNKNOWN`; trusted
  required-path policy denies it before invocation. Generic resource units remain
  separate from monetary eligibility.
- Hard constraints and outcome criteria remain separate. Only explicit
  `HARD + CRITICAL_RUNTIME` constraints participate in final runtime verification;
  legacy descriptive constraints preserve M0/M1 behavior. Each participating
  constraint requires current qualified proof through deterministic enforcement or an
  observation, and missing, stale, incomparable, assertion-only, or contradictory proof
  cannot produce final `VERIFIED`.

### Coverage and phase-boundary check

- G-01 through G-10 retain explicit task, file, test, red behavior, minimal correction,
  regression, and green commit coverage in sections 5 and 9.
- G-11 and G-13 remain scheduled in C1; G-12 remains deferred to M5; G-14 remains a
  quarantined optional retention/adaptation/removal decision after deterministic work.
- The committed M0 21-test, M1 13-test, M2 31-test, and five worker-boundary security
  contracts remain regression gates; no existing behavior is weakened to make a new
  test pass.
- Worker/provider output remains non-authoritative; fixture proof remains distinct from
  live proof; provider selection and live trials remain outside this plan; M3 remains
  blocked; M5 boundaries remain deferred; and no promotion, commit, push, PR, or deploy
  capability is introduced.

### Remaining unresolved decisions

1. Which zero-paid external model/provider, if any, can satisfy the later M2 live gate.
   This plan deliberately does not select one.
2. Whether the quarantined OpenAI adapter is retained for separately authorized optional
   use, adapted behind the broker later, or removed. This does not block deterministic
   correction because it remains unreachable.
3. Whether the selected future provider's fixed transport requires any provider-specific
   pre-live control. General transport hardening remains M5.

No other material contradiction remains in the corrective plan itself. The documented
architecture/gate contradictions are inputs to C1 and C9, not silently assumed fixed.

## 11. Explicit Stop Point

Stop immediately after Task C9 has:

- passed and recorded the complete deterministic corrective gate;
- labeled fixture evidence separately from live evidence;
- recorded `PROVIDER UNSELECTED — LIVE TRIALS PENDING`;
- left M2 unapproved; and
- preserved a clean working tree.

At that stop point, do **not**:

- select, configure, install, authenticate, or call a provider;
- decide that free quota is sufficient without evidence;
- run live coding trials;
- mark M2 approved;
- begin M3; or
- implement any M5 hardening.

Provider eligibility/selection and the required authorized live trials require a new
explicit user review after the deterministic corrective sequence.
