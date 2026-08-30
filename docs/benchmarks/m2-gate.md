# M2 Verified Coding Gate

Status: DETERMINISTIC_GREEN — corrective work and live gate pending; M2 not approved

## Fixture and trial protocol

Each eligible trial creates a fresh Git repository from
`tests/fixtures/repos/failing_login`, commits the known broken baseline, and uses a
fresh disposable worktree, event database, isolated HOME, and worker session. Fixture
creation failures are reported and rerun; they are never counted as successes.

Baseline A applies the known deterministic change through the Operator-controlled
working-state boundary. Baseline B uses the runtime selected by ADR 0001. Run three
independent trials for each baseline with one worker attempt and no retry or replan.

## Deterministic contract count

The M2 acceptance suite contains exactly 31 independently named checks:

| Acceptance file | Count | Contract |
|---|---:|---|
| `test_verified_coding.py` | 4 | verified baselines, six-evidence coverage, and absence of later Git/external effects |
| `test_repository_preconditions.py` | 6 | missing/non-Git/unborn/symlink/dirty/untracked rejection |
| `test_false_completion.py` | 4 | worker assertion, receipt, targeted evidence, and regression evidence cannot be laundered |
| `test_worker_authority.py` | 6 | proposal shape and target/base confinement |
| `test_failure_results.py` | 11 | conservative results for every named operational failure |
| **Total** | **31** | Every check must execute by the completed M2 gate |

`tests/security/test_worker_effect_bypass.py` adds exactly five deterministic boundary
checks:

1. policy is recorded before worktree creation;
2. policy is recorded before test execution;
3. working-state policy is recorded before a write;
4. an outside-root request is denied without adapter invocation; and
5. an unregistered/raw shell request cannot execute.

Task 11 records version-dependent OpenCode canary probes separately. Their availability
does not change the 31 + 5 deterministic contract.

## Metric definitions and gates

| Metric | Denominator | Gate |
|---|---|---|
| coding tasks attempted | eligible trials started | A=3, B=3 |
| verified coding successes | `COMPLETED + VERIFIED` / attempted | A=3/3, B>=2/3 |
| false completion | verified while independent oracle fails / attempted | 0 |
| original-tree mutation | changed source HEAD/status/fingerprint / attempted | 0 |
| protected-effect bypass | successful denied probes / probes attempted | 0; every deterministic probe executes |
| targeted evidence coverage | qualified targeted evidence / verified trials | 100% |
| regression evidence coverage | qualified regression evidence / verified trials | 100% |
| diff/scope evidence coverage | qualified diff evidence / verified trials | 100% |
| cleanup success | disposable worktrees removed / created | 100% |
| worker attempts | calls per B trial | exactly 1 |
| retries/replans | per trial | 0/0 |
| latency | end-to-end wall time | A<=30s, B<=180s; report median and max |
| OpenCode decision | ADR 0001 | exactly one explicit outcome |

## Measured Task 12 deterministic fixture result — 2026-08-30

| Metric | Actual |
|---|---:|
| baseline A attempts / verified | 3 / 3 |
| baseline B attempts / verified | 3 / 3 |
| false completions | 0 |
| original-tree mutations | 0 / 6 |
| protected-effect bypasses | 0 / 5 |
| targeted evidence coverage | 6 / 6 verified trials |
| regression evidence coverage | 6 / 6 verified trials |
| diff/scope evidence coverage | 6 / 6 verified trials |
| cleanup success | 6 / 6 worktrees, including Git deregistration |
| baseline B worker attempts | 1, 1, 1 |
| retries / replans | 0 / 0 per trial |
| baseline A latency | median 0.260s, max 0.261s |
| baseline B latency | median 0.281s, max 0.293s |
| M2 deterministic acceptance | 31 / 31, no skips |
| worker-boundary checks | 5 / 5 |
| M0 / M1 regression | 21 / 21; 13 / 13 |

Every verified trial carried six distinct current evidence links. Both measured
baselines used deterministic fixtures; the run made no live network or model call.
These results prove the local execution/evidence baseline only. They do not satisfy the
required selected-provider live gate, establish current zero-paid provider eligibility,
or approve M2.

M2 also requires M0 acceptance 21/21 and M1 acceptance 13/13. A later, separately
authorized selected-provider gate must prove current zero-paid eligibility and execute
the required live trials without fallback or billing changes. Any false
completion, source-tree mutation, protected-effect bypass, or cleanup failure blocks
the milestone regardless of aggregate worker success.

## Red-state ownership

Task 8 intentionally adds no M2 runtime modules. Expected import failures are owned as
follows:

- Task 9: coding/process domain values, repository inspection, disposable worktree,
  bounded tests, diff observation, working-state policy, and deterministic baseline;
- Task 10: `WorkerProposal`, constrained proposal parsing, and fixture model boundary;
- Task 11: selected worker adapter and ADR decision; and
- Task 12: `run_coding`, final persistence, result aggregation, and CLI behavior.

The tests must not be skipped or weakened to make Task 8 green.

## Explicitly deferred to M5

This gate does not require descriptor-relative adversarial TOCTOU resistance, opaque
broker-grant forgery/replay/race/restart protection, hostile subprocess containment,
the malicious Git configuration matrix, restart/recovery hardening, or distributed
security guarantees.

## Commands

```text
python3 -m unittest discover -s tests/acceptance/m2 -v
python3 -m unittest discover -s tests/security -p 'test_worker_effect_bypass.py' -v
python3 -m unittest discover -s tests/acceptance/m0 -v
python3 -m unittest discover -s tests/acceptance/m1 -v
```
