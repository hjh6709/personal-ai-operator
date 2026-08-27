# Personal AI Operator — Product Brief

## 1. Problem

Current AI assistants can produce useful answers, but they often fail as dependable operators because they:

- confuse generated claims with verified outcomes,
- expose too much model/agent/tool complexity to users,
- require unnecessary clarification and approval,
- retain stale or weakly sourced memory,
- treat tool success as task success,
- overuse multi-agent debate when deterministic verification would be stronger,
- and prematurely claim completion.

The product should behave less like a chat interface that suggests work and more like a careful operator that can understand a goal, execute toward it, verify the result, and report the most useful recommendation.

## 2. Product Goal

Create a personal AI operator that allows the user to state a goal in natural language while the system internally manages:

- intent interpretation,
- success criteria,
- execution planning,
- model/worker/tool choice,
- safe side effects,
- evidence collection,
- verification,
- memory,
- recovery,
- and result presentation.

The user should not need to choose agents, models, tools, review levels, or orchestration strategies for ordinary tasks.

V1 is local-first: execution content, evidence, and memory are not uploaded or synchronized by default. External disclosure occurs only through a user-authorized task capability, and persisted execution or memory data must be deletable.

## 3. Product Promise

> Tell the system what outcome you want. It will determine how to accomplish it, verify whether it truly happened, and return the best justified result with only the important evidence and decisions exposed.

## 4. Product Principles

### 4.1 Simple Outside, Rigorous Inside

The user-facing surface should remain minimal. Internal complexity should exist only when it improves reliability.

### 4.2 Recommendation First

When multiple reasonable answers exist, the system should return:

1. the recommended choice,
2. the decisive reasons,
3. when an alternative would become preferable.

### 4.3 Evidence Before Completion

A worker's assertion is never sufficient evidence for a critical outcome.

### 4.4 Minimum Necessary Interruption

The system should:

- infer safely when reversible,
- inspect when information is locally available,
- research when externally verifiable,
- and ask the user only when material ambiguity or authority remains.

### 4.5 Quality First, Subject to Hard Constraints

Quality priority is approximately:

1. Safety
2. Correctness
3. Requirement satisfaction
4. Evidence quality
5. Reliability
6. Completeness
7. User preferences
8. Latency
9. Cost

Cost being last does **not** mean unlimited spending. Explicit user budget and authority constraints remain hard constraints.

### 4.6 Conservative Uncertainty

Prefer an explicit `UNVERIFIED` result over a false `VERIFIED` completion.

### 4.7 Complexity Must Prove Its Value

Before adding vector retrieval, multi-agent review, learned routing, or other advanced components, compare them with a simpler baseline and require measurable improvement.

## 5. Primary User Experience

The normal experience is:

`User Goal → Work → Result Card`

The Result Card should emphasize:

1. result / recommendation,
2. core reason,
3. verification status,
4. actual impact or changes,
5. required next action, if any.

Example:

```text
Completed and verified.

Result
The login issue was fixed.

Cause
The expired-token path bypassed the existing validator.

Verification
✓ Targeted tests passed
✓ Full regression suite passed
✓ No unexpected files changed

Impact
2 files changed. No external systems affected.

Recommendation
Keep the current fix.
```

## 6. User-visible States

- `Completed and verified`
- `Completed, but only partially verified`
- `Completed, but unverified`
- `Partially completed`
- `User decision required`
- `Could not complete`

Internal execution detail is available through progressive disclosure, not shown by default.

“Completed” describes whether planned work stopped, not whether the goal was proven. User-visible wording must combine execution and verification state: an execution that ended without sufficient evidence must never be presented as an unqualified success. For recommendations, verification means the decision criteria and evidence requirements were met; it does not claim that a forecast or preference-dependent choice is objectively true.

## 7. V1 Target Workflows

### Verified Coding

The operator can inspect a repository, modify a sandbox/worktree, test the change, check the diff, and prove whether the requested behavior was achieved.

Applying a sandbox change to the user's working tree, creating a Git commit, pushing, opening a pull request, and deploying are distinct effects. The goal and policy determine which, if any, are authorized.

### Evidence-backed Research / Recommendation

The operator can inspect project facts, gather authoritative/current external evidence, compare alternatives, identify assumptions and reversal conditions, and return a recommendation.

Time-sensitive results state their evidence horizon (“as of” time) and separate facts, assumptions, and recommendations.

## 8. Explicit Non-goals for V1

V1 is not intended to provide:

- broad email/calendar/slack automation,
- payment or financial execution,
- a distributed multi-agent swarm,
- autonomous self-improvement,
- learned planning/routing,
- a universal MCP marketplace,
- vector-first memory,
- a graph database,
- formal verification,
- or a production-grade multi-user SaaS platform.
