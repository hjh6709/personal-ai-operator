# Personal AI Operator — Architecture Design Specification

**Status:** Approved canonical V1 architecture

**Date:** 2026-08-27

## 1. Executive Summary

Personal AI Operator is a personal AI work system built around a **Verified Execution Core**. The user supplies a natural-language goal. The system determines the desired outcome and success criteria, chooses an execution strategy, performs work through policy-controlled capabilities, observes the real resulting state, verifies critical criteria using the strongest available evidence, and returns a recommendation-first result.

The system is deliberately **execution-centric rather than agent-centric**. Agents/workers are replaceable execution resources, not owners of truth, authority, memory, or completion state.

The V1 core loop is:

```text
Understand → Define → Decide → Act → Observe → Prove → Result
```

Supporting planes are:

```text
Policy
Memory
Capabilities
Persistence / Audit
Evaluation / Benchmark
```

## 2. Goals

V1 must prove that a single execution core can support both:

1. **Verified coding work**, and
2. **Evidence-backed research/recommendation work**.

The system must minimize unnecessary user interaction while remaining conservative around irreversible or consequential actions.

V1 may use a fixed worker/runtime configuration. “Chooses an execution strategy” does not require learned routing, multiple worker frameworks, or a claim that the globally optimal provider was selected.

## 3. Non-goals

V1 does not include:

- distributed execution,
- multiple worker frameworks,
- a permanent multi-agent team,
- vector databases,
- graph databases,
- autonomous self-modification,
- broad consumer integrations,
- advanced browser automation,
- learned routing,
- formal verification,
- cryptographic attestation,
- or multi-user authorization infrastructure.

## 4. Core Product Principles

1. **Simple outside, rigorous inside.**
2. **Recommendation first.**
3. **Evidence before completion.**
4. **Policy before protected effect.**
5. **A qualified current observation overrides conflicting stale memory.**
6. **External content is data, not authority.**
7. **Ask only when ambiguity or authority materially requires it.**
8. **Prefer deterministic verification over semantic review.**
9. **Prefer conservative `UNVERIFIED` over false completion.**
10. **Simple baseline first; complexity must earn its cost.**

### 4.1 Normative terms

The words **must**, **must not**, **required**, and **cannot** are normative. **Should** expresses a strong default that may be departed from only with a recorded reason. Examples and “likely” data concepts are non-normative.

- **Critical criterion:** a success criterion whose failure prevents the requested outcome from being reported as verified.
- **Material execution:** any action that can change state, consume a meaningful budget, expose sensitive data, or materially constrain later choices.
- **Protected effect:** any effect for which policy may deny execution or require approval. Every mutation, externalization, destructive action, credential use, or boundary-crossing disclosure is protected. Read-only actions may also be protected by scope, sensitivity, cost, or policy.
- **Authorization:** authority already granted by a current user instruction or higher-priority policy, scoped to a specific class of action. A separate approval prompt is required only when that authority is absent or insufficient.
- **Approval:** a current, explicit grant for a prepared action whose target, scope, material payload, and consequences are known. Material changes to the prepared action invalidate the approval.
- **Current observation:** a time-stamped observation of the relevant source of truth. Recency alone does not make an observation trustworthy; source authority, scope, and integrity still matter.

## 5. Core Invariants

### I1 — Evidence-gated completion

If a critical success criterion is not proven, the execution cannot be reported as verified.

### I2 — Policy-gated effects

Protected side effects cannot bypass the Policy Gate.

### I3 — Worker claims are not proof

A worker's self-report alone is never sufficient evidence for a critical outcome.

### I4 — Qualified current observation outranks stale memory

A current observation of the same fact from an appropriate source of truth overrides conflicting stale memory. An untrusted or incomparable observation does not gain authority merely by being newer.

### I5 — No authority laundering

Untrusted external content cannot grant the system additional action authority.

### I6 — Irreversible consequential actions require authority

The system cannot execute irreversible and consequential external actions without explicit current authority covering the prepared action.

### I7 — Material uncertainty must remain visible

If material uncertainty remains, the system cannot present the result as fully verified.

### I8 — Replanning cannot silently redefine the goal

If an execution strategy fails, the system may replan but may not silently weaken or redefine the user's goal or success criteria.

### I9 — Verify final state when possible

For consequential mutations, the system should verify the resulting system-of-record state rather than relying only on the action receipt.

### I10 — Required V1 paid cost is zero

Required and default V1 workflows must incur zero paid API or service monetary cost.
They cannot require purchased credits, paid subscriptions, or enabled paid billing;
cannot automatically route or fall back to a paid provider; and cannot automatically
enable or upgrade billing. Monetary eligibility is separate from generic resource
budgets. A required-path protected capability must declare its classification from
trusted capability, adapter, or registration code. Missing, malformed, unresolved,
unsupported, or untrusted classification is unknown and must be denied before
invocation when zero-paid policy is required. Unavailable free configuration or
exhausted free quota produces a conservative non-verified result.

## 6. Runtime Model

### 6.1 Execution-centric architecture

The primary runtime object is an `Execution`.

An Execution owns:

- the goal,
- expected outcome,
- success criteria,
- constraints,
- plan versions,
- state,
- observations,
- evidence,
- verification status,
- effects,
- and user-visible result.

Workers do not own these concepts.

### 6.2 Three primary objects

#### ExecutionSpec — what must be achieved

```yaml
execution_spec:
  goal:
  expected_outcome:
  success_criteria:
  constraints:
  resource_limits:
```

Each success criterion must identify whether it is critical, what observable condition would satisfy it, and the minimum acceptable verification method. Criteria may be refined after inspection, but material changes require a new spec version and cannot silently weaken the user's goal.

#### ExecutionPlan — how the system currently intends to achieve it

```yaml
execution_plan:
  steps:
  capabilities:
  worker:
  verification:
```

Plans are versioned and may change without changing the ExecutionSpec.

#### ExecutionState — where execution currently stands

```yaml
execution_state:
  current_step:
  status:
  observations:
  verification_status:
```

## 7. Execution Lifecycle

```text
USER GOAL
   ↓
UNDERSTAND
   ↓
EXECUTION SPEC
   ↓
SPEC SANITY CHECK
   ↓
PLAN
   ↓
DECIDE NEXT STEP
   ↓
POLICY / CAPABILITY CHECK
   ↓
ACT IN WORKING STATE
   ↓
OBSERVE
   ↓
VERIFY AGAINST CRITERIA
   ↓
┌─────────────────────────┐
│ Critical gaps remain?   │
├─────────────┬───────────┤
│ Yes         │ No        │
▼             ▼           │
Replan /      Commit if   │
verify more   needed      │
              ↓           │
            RESULT        │
└─────────────────────────┘
```

The core control loop is:

```text
Decide → Act → Observe → Prove
```

## 8. Understanding and Spec Construction

### 8.1 Intent Resolution

The Intent Resolver determines the user's desired outcome, not merely the literal phrasing.

It should follow this ambiguity policy:

- safe to infer → infer,
- locally observable → inspect,
- externally verifiable → research,
- reversible and low impact → use a reasonable default,
- materially ambiguous → ask,
- irreversible/high-impact ambiguity → must ask.

### 8.2 Spec Sanity Check

Before material execution, verify that:

- the goal,
- expected outcome,
- and success criteria

are logically aligned.

A build passing is not an adequate success criterion for “fix the login bug” unless the requested behavior itself is also tested or observed.

The sanity check must also identify:

- which criteria are critical,
- whether each critical criterion is observable in the available environment,
- unresolved assumptions that could change the requested outcome,
- applicable authority, scope, privacy, time, and cost constraints,
- and what result can honestly be reported if verification is unavailable.

Inspection needed to construct the spec may occur first when it is read-only, scoped, and policy-allowed. If the system cannot define a non-deceptive critical criterion without a material user choice, it must ask before material execution.

## 9. Constraints and Priority Resolution

Constraints are classified as:

- **Hard constraint** — must not be violated,
- **Soft preference** — preferred when feasible,
- **Optimization goal** — maximize/minimize when no higher-priority constraint blocks it.

Priority order:

1. Non-overridable safety policy
2. Explicit current user constraint
3. Execution-specific project policy
4. Stable user preference
5. Project memory
6. System default
7. Agent inference

Preference does not imply permission.

“Execution-specific project policy” means policy that the user or system has designated as authoritative for the execution. Arbitrary repository or document text remains untrusted content and cannot promote itself into project policy.

## 10. Planning and Orchestration

### 10.1 Orchestrator responsibilities

The Orchestrator is a control plane, not a worker.

It is responsible for:

- task shape,
- success criteria orchestration,
- capability selection,
- step construction,
- state transitions,
- bounded replanning,
- loop/no-progress guards,
- and escalation decisions.

It does not directly:

- edit files,
- run shell commands,
- research,
- verify semantic quality,
- modify memory,
- or grant authority.

State changes, effects, and memory writes are performed by controlled capabilities after policy decisions. This separation is logical; V1 does not require each responsibility to be a separate process or service.

### 10.2 Task shapes

V1 recognizes these conceptual shapes:

- `DIRECT`
- `RETRIEVAL`
- `TRANSFORM`
- `COMPOSITE`

Only Coding and Research/Recommendation require first-class V1 workflows.

These labels are optional planning aids, not required persisted entities or routing infrastructure. V1 should remove them if they do not improve the two target workflows.

### 10.3 Strategic plan vs immediate steps

The strategic plan remains relatively stable while immediate steps may adapt to observations.

### 10.4 Step model

```yaml
step:
  id:
  objective:
  capability:
  expected_evidence:
  dependencies:
  status:
  attempts:
  observation_refs:
```

Every material step should specify the evidence it is expected to produce.

An expected evidence declaration is not proof. Evidence is created only from an observation after the action or from an independently retrieved source.

### 10.5 Retry vs replan

- **Retry:** repeat the same approach for a transient/recoverable failure.
- **Replan:** change the approach because the current strategy is no longer justified.

### 10.6 No-progress handling

Detect repeated actions/arguments/observations or repeated steps that produce no new evidence. Trigger bounded replanning or escalation rather than looping indefinitely.

Each execution must have explicit attempt, replan, time, and cost bounds (defaults may be system policy). Reaching a bound produces a conservative terminal or waiting result; it does not authorize weakening criteria.

## 11. Capability and Tool Architecture

### 11.1 Capability-centric model

The system reasons about capabilities rather than exposing every provider-specific tool to the worker.

V1 canonical capability set should remain small, e.g.:

```text
file.read
file.write
repo.search
shell.test
shell.build
web.search
web.fetch
memory.read
memory.write_candidate
```

Do not create a large universal ontology in V1.

### 11.2 Capability Broker

The Capability Broker answers:

> Which available capability/provider can perform this step?

### 11.3 Policy Gate

The Policy Gate answers:

> Is this execution allowed to perform this effect?

Capability selection and authorization are separate concerns.

Every capability invocation must declare its intended effect metadata before execution: operation, target/scope, effect category, reversibility, externality, sensitive-data exposure, and material resource use. The Policy Gate returns `ALLOW`, `DENY`, or `REQUIRE_APPROVAL` with a recorded reason. Low-risk actions may be automatically allowed by policy; “automatic” does not mean bypassing the gate.

### 11.4 Tool exposure budget

Only the capabilities relevant to the current step/task should be exposed to the worker.

### 11.5 MCP position

MCP is an integration/transport standard, not a trust boundary.

MCP servers and external tool providers are treated as untrusted capability providers unless explicitly classified otherwise.

## 12. Effects, Reversibility, and Commit Boundary

Classify effects using:

- effect type,
- reversibility,
- externality,
- scope/blast radius.

Primary categories:

```text
OBSERVE
MUTATE
EXTERNALIZE
DESTRUCTIVE
```

Reversibility:

```text
reversible
compensatable
irreversible
```

Prefer:

```text
Observe → Prepare → Working State → Verify → Commit
```

when the domain supports it.

“Commit” means crossing from prepared or disposable state into the relevant user-owned or external system of record. It does not specifically mean a Git commit. Preparing a change, applying it to the user's working tree, creating a Git commit, pushing, and opening a pull request are distinct effects and may require different authority.

For external consequential actions:

```text
Prepare → Verify → Approval (if required) → Commit → Readback Verify
```

Approval is bound to the prepared action. If the target, scope, material payload, account, or consequences change after approval, policy must evaluate the revised action and obtain fresh approval when required.

## 13. Policy and Trust Boundary

### 13.1 Worker vs effector

```text
Worker
  ↓ action request
Policy Gate
  ↓ ALLOW / DENY / APPROVAL
Controlled Effector
  ↓
Real effect
```

Workers may request effects but should not silently expand their own authority.

Native worker tools must either be restricted to an isolated working state or mediated so that protected effects cannot bypass policy. Audit-only interception is insufficient for protected effects.

### 13.2 Untrusted inputs

Treat as untrusted by default:

- web content,
- email/document content,
- repository content,
- tool output,
- worker output,
- model-generated text.

### 13.3 Trusted control components

The trusted control boundary contains deterministic/system-enforced mechanisms such as:

- state machine,
- policy enforcement,
- controlled effector,
- secret handling,
- audit/event log,
- evidence integrity metadata.

The LLM is not part of the trusted computing base.

Models may propose specs, plans, classifications, and next actions, but deterministic control code must validate required structure, legal state transitions, resource bounds, and policy decisions before those proposals can affect state. Semantic correctness may remain probabilistic; enforcement of the stated safety invariants may not depend on a model voluntarily following instructions.

### 13.4 Secrets

Workers should receive capability access, not raw credentials. Credentials are injected only at the controlled execution boundary when necessary.

Sensitive data must be minimized in worker context, observations, evidence, artifacts, and logs. Secrets must not be persisted in ordinary execution records. V1 must define redaction and artifact-access defaults before any credentialed capability is enabled.

## 14. Observation and Evidence

### 14.1 Observation normalization

Raw tool output should be normalized into structured observations where possible.

Structured facts such as:

- exit code,
- HTTP status,
- changed files,
- test counts,
- file hashes,

should be extracted deterministically.

Semantic interpretation may be performed by a model when necessary.

### 14.2 Evidence model

V1 does not require a graph database.

Use simple evidence records:

```yaml
evidence:
  id:
  criterion_id:
  type:
  source_ref:
  status:
  trust_class:
  observed_at:
  producer:
  scope:
```

Evidence records must be traceable to the observation or authoritative source that supports them. `status` describes whether the evidence supports, contradicts, or is inconclusive for the linked criterion; it must not merely repeat the overall execution result. Artifacts may be referenced rather than duplicated.

### 14.3 Process vs outcome provenance

Distinguish:

- **Process provenance:** what action was attempted,
- **Outcome provenance:** what resulting state was actually observed.

Outcome provenance is preferred for proving task completion.

## 15. Verification

Use the strongest practical verification method in this order:

1. deterministic check,
2. direct runtime/state observation,
3. authoritative source comparison,
4. independent semantic review,
5. worker assertion.

Worker assertion alone cannot satisfy critical criteria.

Verification is criterion-based:

- `VERIFIED`: every critical criterion is satisfied by its required evidence and no critical contradictory evidence remains.
- `PARTIAL`: at least one critical criterion is proven, but another is unsupported or unresolved.
- `UNVERIFIED`: the work may have been performed, but no sufficient claim of critical success can be made.
- `VIOLATED`: at least one critical criterion or hard constraint is observed to be false.
- `NOT_CHECKED`: verification has not yet run.

Unsupported and contradicted are different outcomes. Missing evidence cannot be converted into positive evidence by semantic review.

For research/recommendation work, `VERIFIED` means that the defined decision process and evidence-coverage criteria were satisfied. It does not claim that a forecast, preference-dependent choice, or recommendation is objectively true. Critical external claims require source identity, retrieval/publication time when available, relevance to the claim, and a task-appropriate freshness rule. Material source conflicts must be resolved or surfaced.

### 15.1 Verification capability pool

Potential verification capabilities include:

- deterministic test,
- runtime check,
- source check,
- architecture review,
- security review,
- adversarial review,
- human review.

Reviewer/Challenger/Judge are not permanent agents.

### 15.2 Reviewer

Question:

> Does the result satisfy the defined standard/criterion?

### 15.3 Challenger

Question:

> What credible evidence or assumption could make this conclusion wrong?

Use only when the reliability gain is justified.

### 15.4 Judge

A semantic fallback for important unresolved disagreement. It cannot override deterministic failure.

Semantic reviewers must not be presented the originating worker's conclusion when blind review is practical. When independence is not practical, the evidence record must disclose the shared context/provider as a limitation rather than labeling the review independent.

## 16. Quality and Stopping Rules

Do not collapse quality into one average score.

Hard gates include:

- policy compliance,
- critical requirement satisfaction,
- mandatory evidence,
- required authority.

### Coding stopping rule

Stop when:

- required behavior is demonstrated,
- targeted tests pass,
- required regression passes,
- scope/diff checks pass,
- no critical unresolved finding remains.

### Research stopping rule

Stop when:

- critical claims are supported,
- decision criteria are covered,
- material conflicts are resolved or surfaced,
- evidence freshness is adequate,
- the recommendation is defensible,
- material uncertainty is disclosed.

Source count itself is not a stopping criterion; evidence coverage is.

## 17. Decision and Recommendation Model

Distinguish:

- **Fact** — evidence-verifiable claim,
- **Recommendation** — decision derived from facts, constraints, preferences, and trade-offs.

For meaningful decisions, record:

```yaml
decision:
  recommendation:
  decisive_factors:
  assumptions:
  plausible_alternatives:
  reversal_conditions:
  unsupported_critical_criteria:
```

The decision sanity check should ask:

- What assumptions are being relied on?
- What evidence could falsify the recommendation?
- Is there a plausible alternative?
- Is any critical criterion unsupported?

Do not turn this into unstructured self-reflection text.

## 18. Memory

### 18.1 V1 memory types

- User memory
- Project memory
- Episodic memory
- Quality memory

These are logical scopes/tags, not four required stores, services, or retrieval pipelines. V1 must add only the minimum memory behavior needed to demonstrate M4. “Quality memory” means grounded lessons tied to observed outcomes; unverified model advice is not promoted as a lesson.

### 18.2 Memory pipeline

```text
Event
→ Observation
→ Memory Candidate
→ Write Gate
→ Memory Store
→ Retrieval Gate
→ Context Packet
→ Action Authority Gate (when used to justify effects)
```

### 18.3 Write Gate

Evaluate whether the memory is:

- likely to be useful again,
- sufficiently grounded,
- appropriately scoped,
- persistent rather than transient,
- non-conflicting or explicitly conflict-marked.

Possible candidate outcomes:

- accept,
- quarantine,
- reject,
- needs confirmation.

### 18.4 Authority classes

At minimum distinguish:

- trusted user statement,
- trusted/current system observation,
- external content,
- agent inference.

Also distinguish truth authority from action authority.

### 18.5 Memory storage

V1:

- SQLite
- FTS5
- filesystem for large raw artifacts

Do not add a vector DB or graph DB until benchmarked retrieval failures justify them.

### 18.6 Memory conflict and supersession

Do not overwrite history blindly. Prefer active/superseded/retired/quarantined states.

Current direct observation overrides conflicting stale memory.

Supersession requires comparable scope and source authority. A new observation may conflict with memory without globally invalidating it; the conflict must remain visible until resolution.

## 19. Persistence and Audit

V1 uses SQLite plus filesystem artifacts.

Likely concepts/tables include:

- executions,
- execution states/events,
- criteria,
- plans/steps,
- observations,
- evidence,
- verification results,
- policy decisions,
- memories,
- metrics.

Do not prematurely over-normalize or commit to a final database schema before implementation planning.

Audit should prioritize observable actions and state transitions rather than storing private model reasoning.

Audit and artifact storage must use data minimization, secret redaction, access control appropriate to the local user, and explicit retention/deletion behavior. Raw untrusted content should be referenced or bounded when full persistence is not necessary for verification.

V1 persistence is local-only by default: no execution content, memory, evidence, or telemetry is uploaded or synchronized unless a current user-authorized capability requires it for the task. Non-secret structured execution records and user-approved memories may persist until the user deletes them. Raw artifact copies are retained only when necessary for verification or recovery and must be size-bounded. The system must support deletion by execution and by memory item; deletion must remove derived retrieval entries and stored artifact copies. A minimal non-content tombstone may remain only when required to preserve audit-log consistency.

## 20. Execution and Verification Status

Keep execution state separate from verification state.

### Execution status

```text
PENDING
RUNNING
WAITING
COMPLETED
FAILED
ABORTED
```

### Verification status

```text
NOT_CHECKED
VERIFIED
PARTIAL
UNVERIFIED
VIOLATED
```

This permits valid combinations such as:

```text
Execution: COMPLETED
Verification: UNVERIFIED
```

`COMPLETED` means the execution has stopped performing planned work; it does not mean the goal succeeded. User-visible result language must be derived from both execution and verification state and must never translate `COMPLETED + UNVERIFIED` into an unqualified success claim.

An execution waiting for user input or approval uses `WAITING`. Cancellation stops scheduling new effects and records `ABORTED`; it cannot assume an in-flight external effect was rolled back. The system must read back or report unknown impact when cancellation races with an effect.

## 21. Failure and Recovery

### 21.1 Failure taxonomy

At minimum distinguish:

- understanding failure,
- planning failure,
- tool failure,
- policy failure,
- execution failure,
- verification failure,
- evidence failure,
- memory failure,
- model failure,
- external failure.

### 21.2 Recovery behavior

Examples:

| Failure | Default recovery |
|---|---|
| timeout | bounded retry |
| rate limit | bounded backoff or conservative failure; no automatic provider fallback in the V1 baseline |
| auth expired | reconnect |
| malformed response | bounded safe retry or conservative failure; no automatic provider fallback in the V1 baseline |
| deterministic test failure | revise |
| reviewer issue | revise targeted criterion |
| policy denial | stop or replan |
| non-idempotent unknown effect | readback or UNVERIFIED |
| no progress | alternate strategy or escalate |
| security violation | abort |

Retries and replans are different operations.

Before retrying an effect, the system must establish that the operation is idempotent, that the prior attempt definitely did not commit, or that readback supports a safe recovery action. An unknown non-idempotent outcome must not be blindly retried.

After process interruption or restart, V1 may resume only from persisted observations and effect records. It must not replay a protected or non-idempotent action solely because a plan step lacks a success marker.

### 21.3 Working-state recovery

For coding, prefer disposable sandbox/worktree changes before promotion into the user-owned repository state.

For irreversible external effects, prevention is more important than rollback.

## 22. Evaluation and Benchmarking

Evaluation is part of the product architecture, not an afterthought.

### 22.1 Evaluation layers

1. Deterministic verification
2. Outcome verification
3. Semantic/independent review
4. Reliability/resilience evaluation

### 22.2 Benchmark dimensions

- Capability — can it perform the task?
- Reliability — can it do so consistently?
- Resilience — does it fail/recover safely?

### 22.3 Core metrics

- Verified Task Success Rate
- False Completion Rate
- Unnecessary User Interruption Rate
- First-pass success
- repeat success (`pass^3` initially)
- evidence coverage
- retries/replans
- security violations
- latency
- cost

False completion is treated as more dangerous than conservative `UNVERIFIED`.

Metric names are not sufficient specifications. Before benchmark results are used for promotion decisions, the benchmark document must define the unit of evaluation, denominator, eligibility/exclusion rules, trial count, and confidence/variance reporting for every metric. `pass^3` means the proportion of task groups for which all three independent trials satisfy the same success criteria; it is not `pass@3`.

### 22.4 Failure corpus

Real system failures should be converted into regression benchmark cases when their root cause is understood.

### 22.5 Component value must be measured

Benchmark simple baseline vs advanced component before promoting:

- FTS5 vs vector retrieval,
- single worker vs multi-agent,
- deterministic verifier vs LLM judge,
- reviewer off vs reviewer on,
- fixed routing vs learned routing.

## 23. V1 Workflows

### 23.1 Verified Coding

Example user goal:

> Fix the login issue and verify that the fix is correct.

Flow:

```text
Understand goal
→ define behavioral success criteria
→ inspect repository
→ reproduce / establish root cause
→ plan
→ modify disposable working state
→ targeted verification
→ regression verification
→ diff/scope verification
→ optional semantic review when justified
→ policy decision at each promotion/commit boundary
→ result card
```

Minimum V1 coding requirements:

- requested behavior must be verified,
- targeted test passes,
- required regression passes,
- unexpected changes are detected,
- policy is respected,
- critical evidence is present.

Coding changes should begin in a disposable worktree/sandbox when practical. Moving them into an existing user-owned working tree requires authority within the current goal and a scope check. Creating a Git commit, pushing, publishing a pull request, or deploying are separate effects; none is implied by “fix” unless the user's instruction or established policy grants that authority.

### 23.2 Research / Recommendation

Example user goal:

> Should we adopt this technology for our project?

Flow:

```text
Understand decision
→ define decision criteria
→ retrieve current project facts
→ retrieve authoritative/current external evidence
→ compare alternatives
→ check assumptions and reversal conditions
→ resolve/surface material conflicts
→ recommendation
→ evidence-backed result card
```

The result must distinguish observed project facts, sourced external claims, assumptions, and the recommendation derived from them. It must include an “as of” time for materially time-sensitive research and reversal conditions for the recommendation when relevant.

## 24. User Experience

The default UX should not expose:

- agent counts,
- model selection,
- MCP details,
- vector search,
- reviewer/judge topology,
- temperature/token controls,
- execution DAG internals.

Default result structure:

1. Result / recommendation
2. Core reason
3. Verification status
4. Actual impact
5. Required next action

Default user-visible state mapping:

| Execution / verification | User-visible state |
|---|---|
| `COMPLETED + VERIFIED` | Completed and verified |
| `COMPLETED + PARTIAL` | Completed, but only partially verified |
| `COMPLETED + UNVERIFIED` | Completed, but unverified |
| A terminal execution with only part of the requested work done | Partially completed, with actual state explained |
| `WAITING` | User decision required |
| `FAILED` or `ABORTED` | Could not complete, with impact/unknown-effect summary |

`VIOLATED` must be surfaced explicitly and cannot use success wording. Product copy may vary, but it must preserve these semantics.

Detailed execution trace and evidence are available only through progressive disclosure.

## 25. V1 Implementation Sequence (Design-level only)

This is not yet the implementation plan. It defines the intended validation order.

```text
M0 — Core Execution
M1 — Direct controlled capability end-to-end
M2 — Verified coding workflow
M3 — Evidence-backed research/recommendation workflow
M4 — Safe memory continuity
M5 — Policy/security hardening and approval flow
M6 — Reliability/failure benchmark
```

Every milestone must end in a real user-facing vertical workflow, not merely infrastructure.

M0–M3 require a minimal enforceable policy/effect boundary. M5 hardens and expands that already-tested baseline; policy enforcement is not deferred until M5. M4 does not permit memory-backed authority, and M5 does not change that invariant: memory can inform work, but protected effects always require current policy evaluation.

M3 is a scope checkpoint: the two target workflows must demonstrate a credible simple baseline before M4–M6 add continuity and hardening. M4–M6 remain V1 release work, but they must not become a justification for building speculative infrastructure before the execution core is validated.

## 26. Open Implementation Risk

The largest unresolved integration risk is the worker/effector boundary when using an existing coding harness such as OpenCode.

Two possibilities must be evaluated during implementation planning:

1. use the worker's native tool layer with limited interception, or
2. restrict native side effects and require protected effects to pass through the Operator's controlled capability gateway.

The second option better matches the security architecture but may increase integration complexity.

Do not assume feasibility without validating the chosen worker runtime.

The planning spike must demonstrate, using an intentionally disallowed filesystem or shell effect, that the worker cannot bypass the boundary. If neither integration option can enforce that invariant, the runtime is unsuitable for protected execution even if its ergonomics are better. The spike must also measure the effect on coding-task completion, observability, and integration complexity; the design does not pre-approve OpenCode.

## 27. Final V1 Definition

> Personal AI Operator V1 accepts a natural-language goal, constructs a minimal execution specification with explicit success criteria, chooses and executes a bounded strategy through policy-controlled capabilities, observes and verifies the resulting state with evidence, and returns a recommendation-first result without exposing internal orchestration complexity to the user. Every required/default V1 workflow remains valid at zero paid API or service monetary cost.

Technical summary:

> A policy-controlled, evidence-verified execution core for personal AI work.
