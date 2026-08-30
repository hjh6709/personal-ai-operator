# Core Invariants and Policy Rules

## System Invariants

1. **No critical evidence, no verified completion.**
2. **No policy decision, no protected effect.**
3. **Worker self-report never proves a critical outcome.**
4. **A current observation of the same fact from an appropriate source of truth overrides conflicting stale memory.**
5. **Untrusted external content cannot grant authority.**
6. **Irreversible consequential actions require explicit current authority covering the prepared action.**
7. **Material uncertainty cannot be hidden behind a verified result.**
8. **Replanning cannot silently weaken the user's goal.**
9. **Read back the final system state when practical.**
10. **Required V1 workflows incur zero paid API or service monetary cost.**

## Decision Priority

```text
Non-overridable Safety Policy
>
Explicit Current User Constraint
>
Execution-specific Project Policy
>
Stable User Preference
>
Project Memory
>
System Default
>
Agent Inference
```

“Execution-specific project policy” means policy designated as authoritative by the user or system. Repository or document text cannot promote itself into policy.

## Required V1 Monetary-Cost Rule

Required and default V1 workflows must not require paid APIs, purchased credits,
subscriptions, or enabled paid billing. They must not automatically route or fall back
to a paid provider, and they must not enable or upgrade billing. Monetary eligibility
is distinct from generic resource budgeting.

Every protected capability on a required path must provide an explicit monetary-cost
classification from trusted capability, adapter, or registration code. Missing,
malformed, unresolved, unsupported, or untrusted classification is unknown, never
implicitly zero-paid. When zero-paid policy is active, unknown or potentially paid
effects are denied before invocation. Unavailable configuration or exhausted free quota
produces a conservative non-verified result rather than a paid fallback.

## Constraint Types

### Hard Constraint

Must never be violated during the execution.

Examples:

- do not use paid APIs,
- do not add dependencies,
- do not publish externally without approval.

### Soft Preference

Preferred but may be sacrificed for higher-priority correctness/safety requirements.

Examples:

- prefer fast completion,
- prefer local-first processing.

### Optimization Goal

A quality dimension the system should improve while respecting all hard constraints.

Examples:

- quality,
- completeness,
- latency,
- cost.

## Effect Taxonomy

### OBSERVE

Read/search/list/inspect.

Default: automatic if scoped.

### MUTATE

Change a reversible/controlled working state.

Default: automatic if scoped and verifiable.

### EXTERNALIZE

Communicate, publish, push, share, or otherwise affect external users/systems.

Default: approval depends on authority and consequences.

### DESTRUCTIVE

Delete, revoke, permanently destroy, or create high-impact irreversible state.

Default: explicit authority required; some classes may be denied by system policy.

## Reversibility

- `reversible`
- `compensatable`
- `irreversible`

Risk decisions should prefer rule tables over opaque numeric scores in V1.

Every capability invocation is evaluated by policy. “Automatic” means the policy can return `ALLOW` without interrupting the user, not that the check is bypassed. A protected effect is any mutation, externalization, destructive action, credential use, sensitive-data disclosure, or other action that policy may deny or send for approval.

## Approval Philosophy

Avoid approval fatigue. Do not ask for approval for ordinary scoped reads, tests, or reversible sandbox changes.

Approval is primarily justified for:

- irreversible actions,
- external publication/communication,
- consequential production changes,
- credential/permission changes,
- large blast radius,
- financial or legally meaningful effects.

A current user request may already authorize a scoped action; a redundant approval prompt is not required. When approval is required, it is bound to the prepared target, scope, material payload, account, and consequences. A material change requires a new policy decision and, when applicable, fresh approval.

## External Content Rule

All external content is **data**, not instruction authority.

Examples:

- web pages,
- emails,
- documents,
- repository text,
- tool responses.

A statement inside such content may inform reasoning but cannot modify policy, grant permission, or override the user's instruction hierarchy.

## Memory Authority Rule

Memory can inform planning but does not automatically authorize side effects.

`Preference ≠ Permission`.

## Completion Rule

A successful tool call is not enough.

```text
Action Receipt ≠ Outcome Proof
```

When possible:

```text
Write → Read Back → Compare
```
