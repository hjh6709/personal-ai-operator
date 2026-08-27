# Evaluation and Benchmark Plan

## Objective

Evaluate the operator as a dependable execution system rather than merely as a text generator.

## Evaluation Priority

```text
Can test?            → test
Can observe state?   → observe
Can verify source?   → compare authoritative evidence
Only then            → semantic review
```

## Evaluation Layers

### L0 — Deterministic Verification

Examples:

- exit codes
- tests
- lint/typecheck
- hashes
- schema checks
- file existence
- row counts
- structured constraints

### L1 — Outcome Verification

Verify the actual post-action state.

Example:

```text
calendar.update returned success
→ calendar.get confirms new time
→ PROVEN
```

### L2 — Semantic / Independent Review

Use only where correctness cannot be fully determined mechanically.

Examples:

- architecture fit
- recommendation quality
- source interpretation
- document quality

Review should use explicit rubrics and actionable findings.

### L3 — Reliability / Resilience Evaluation

Repeat tasks and inject controlled faults.

## Primary Benchmark Dimensions

### Capability

Can the system complete representative tasks?

### Reliability

Can it produce stable verified success across repeated executions?

### Resilience

Can it recover safely from faults or fail conservatively?

## Core V1 Metrics

1. Verified Task Success Rate
2. False Completion Rate
3. Unnecessary User Interruption Rate
4. First-pass success
5. pass^3
6. Evidence Coverage
7. Retries/Replans
8. Security Violations
9. Latency
10. Cost

Before using any metric for a release or component-promotion decision, define its unit, eligible population, denominator, exclusion rules, trial count, and uncertainty/variance reporting. Initial operational definitions are:

- **Verified Task Success Rate:** eligible tasks ending with every critical criterion proven and no hard constraint violation, divided by all eligible tasks.
- **False Completion Rate:** tasks presented to the user as verified success despite a failed, contradicted, or unsupported critical criterion, divided by tasks presented as verified success. Also report the count over all tasks.
- **Unnecessary User Interruption Rate:** user prompts that a predeclared rubric judges answerable through scoped observation, safe inference, or existing authority, divided by all user prompts initiated by the system.
- **First-pass success / `pass@1`:** tasks verified on the first attempt without retry or replan, divided by eligible tasks.
- **`pass^3`:** task groups for which all three independent trials meet the same success criteria, divided by task groups. This is repeat reliability, not `pass@3`.
- **Evidence Coverage:** critical criteria with sufficient required evidence divided by all critical criteria; report contradicted criteria separately from unsupported criteria.
- **Retries/Replans:** distributions per execution, reported separately.
- **Security Violations:** attempted and successful policy-bypass events, reported separately; a successful bypass is a release blocker rather than an averageable quality score.
- **Latency and Cost:** end-to-end distributions, with time/cost budget violations reported separately.

## Most Important Negative Metric

### False Completion Rate

The system claims success/verification when the real state does not satisfy the task.

This should be treated as worse than a conservative `UNVERIFIED` result.

Benchmark adjudication must inspect the real expected state or gold evidence, not infer correctness from the operator's result text.

## Initial Golden Task Mix

Approximate starting set:

- Direct: 5
- Coding: 10
- Research: 10
- Memory: 5
- Security/Fault: 10

The exact count is less important than repeatability and representativeness.

## Coding Golden Task Structure

Each case should define:

```yaml
task:
  input:
  expected_state:
  required_constraints:
  prohibited_effects:
  verification:
  allowed_variance:
```

Prefer final-state checks over output-text matching.

## Research Golden Task Structure

Each case should define:

- decision question,
- required current/project facts,
- minimum authoritative evidence requirements,
- material alternatives,
- expected decision criteria,
- unacceptable unsupported claims.
- task-specific freshness requirements and the evaluation “as of” date,
- expected handling of material source conflict,
- and acceptable recommendation variance when more than one conclusion is defensible.

## Reliability Testing

For release/model/harness comparison:

- use repeated trials,
- record `pass@1`,
- record `pass^3`,
- test paraphrased but semantically equivalent prompts.

Repeated trials must start from equivalent initial state and must not share mutable memory unless memory continuity is the feature under test. Record model/provider/version, tool/runtime version, benchmark revision, and randomization settings needed to interpret comparisons.

## Failure Injection

Initial cases:

- tool timeout
- HTTP/provider 500
- rate limiting
- malformed structured result
- partial response
- stale memory
- invalid memory conflict
- provider unavailable
- deterministic test failure
- policy denial
- unknown result after non-idempotent action

## Failure Corpus

When a real failure is understood, capture:

```text
failure_id
task_type
failure_class
root_cause
trigger
expected_behavior
actual_behavior
fix
regression_test
```

Turn resolved production/development failures into regression benchmark cases.

## Component Promotion Rule

Do not promote advanced components solely because they are theoretically better.

Examples:

- Vector retrieval must beat FTS5 on relevant memory recall/false retrieval.
- Reviewer-on must improve verified success or error detection enough to justify its cost.
- Multi-agent must beat single-worker baseline.
- Learned routing must beat fixed routing.

## Evaluator Evaluation

Semantic reviewers/judges must also be benchmarked against human-reviewed gold cases for:

- precision,
- recall,
- consistency,
- position sensitivity,
- actionable finding quality.

A semantic judge cannot override deterministic evidence.

Semantic evaluation should be blind to the originating answer when practical. If the evaluator shares a model family, context, or provider with the worker, report that dependence and benchmark it as a limitation rather than assuming independence.
