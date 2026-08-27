# V1 Scope and Milestones

## Scope Rule

V1 exists to validate the Verified Execution Core, not to demonstrate the largest number of integrations.

## In Scope

- execution-centric runtime
- explicit success criteria
- spec sanity checks
- bounded planning/replanning
- controlled capabilities
- policy boundary
- working-state/sandbox changes
- observation normalization
- evidence records
- deterministic and outcome verification
- SQLite persistence
- FTS5 memory retrieval
- coding workflow
- research/recommendation workflow
- basic result UI
- benchmark harness

## Out of Scope

- distributed orchestration
- broad MCP ecosystem support
- Gmail/Calendar/Slack integration
- autonomous browser operator
- vector database
- graph database
- multi-user tenancy
- self-modifying prompts/policies
- learned routing
- autonomous skill creation
- permanent reviewer/challenger/judge agents

## Milestone M0 — Core Execution

Goal: Prove the runtime state model without requiring an LLM.

Demonstration:

> “Check whether file X exists.”

Flow:

`Goal → ExecutionSpec → Criterion → Deterministic Capability → Observation → Verification → Result`

Acceptance:

- execution and verification states are distinct,
- evidence is attached to criteria,
- false `VERIFIED` completion is impossible when evidence is absent.
- execution completion and verification success remain distinct in persisted and user-visible results.

## Milestone M1 — Controlled Direct Capability

Goal: Prove the policy/effect boundary.

Capabilities:

- file read
- limited file write in controlled working state
- deterministic readback

Acceptance:

- side effect passes policy,
- result is read back when applicable,
- effect history is auditable.
- automatic low-risk actions still pass through an enforceable policy decision.

## Milestone M2 — Verified Coding Workflow

Goal: Deliver the first real agent workflow.

User story:

> “Fix this failing test and verify the fix.”

Flow:

`Goal → Criteria → Repo Inspect → Worker → Working Change → Target Test → Regression → Diff Check → Result`

Acceptance:

- requested behavior demonstrated,
- targeted verification passes,
- required regression passes,
- unexpected scope changes detected,
- no protected side effect bypasses policy,
- user receives evidence-backed result.

Preparing worktree changes, applying them to a user-owned tree, committing, pushing, and deploying are treated as separate effect boundaries.

## Milestone M3 — Research / Recommendation

Goal: Prove evidence-backed decision support through the same core.

User story:

> “Should this technology be adopted in this project?”

Acceptance:

- decision criteria created,
- current project facts considered,
- authoritative/current external sources used for critical claims,
- material conflict surfaced or resolved,
- explicit recommendation returned,
- assumptions/reversal conditions recorded when relevant.
- material time-sensitive claims include an evidence horizon and source provenance.

## Milestone M4 — Safe Memory Continuity

Begin M4 only after M2 and M3 demonstrate credible simple baselines for both target workflows. This checkpoint prevents memory and hardening work from masking a core execution design that has not yet been validated.

Goal: Reuse prior project/user context without allowing memory to override current reality or create authority.

Acceptance:

- scoped durable memory,
- provenance retained,
- supersession supported,
- stale memory loses to a current observation of the same fact from an appropriate source of truth,
- memory cannot grant protected action authority.

## Milestone M5 — Policy and Approval Hardening

Goal: Make the autonomy/authority boundary explicit.

This milestone hardens the minimal enforceable boundary already required by M1–M3; it does not introduce policy enforcement for the first time.

Acceptance:

- irreversible/consequential effects require appropriate authority,
- external untrusted content cannot escalate authority,
- Prepare → Verify → Approval → Commit → Readback supported for selected action type,
- failures produce an impact summary.
- approval is bound to a prepared target, scope, material payload, account, and consequence set.
- cancellation or restart never blindly retries an unknown non-idempotent effect.

## Milestone M6 — Reliability and Failure Benchmark

Goal: Determine whether the operator is repeatable and safely recoverable.

Initial metrics:

- Verified Task Success Rate
- False Completion Rate
- Unnecessary User Interruption Rate
- First-pass success
- pass^3
- retry/replan count
- evidence coverage
- security violations
- latency and cost

Fault cases should include:

- timeout
- malformed result
- provider unavailable
- rate limit
- stale memory
- policy denial
- deterministic test failure
- unknown non-idempotent effect

## Post-V1 Candidate Expansion

Only after baseline evidence justifies it:

- additional integrations
- browser automation
- specialized reviewers
- challenger/adjudicator
- vector or hybrid memory retrieval
- multi-worker execution
- adaptive routing
- scheduled/event-driven triggers
