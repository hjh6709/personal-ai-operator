# M0 Acceptance and Benchmark Gate

## Contract

M0 proves one LLM-free vertical slice through the public workflow:

`run_direct_file_exists(path: Path, authority: AuthorityContext) -> ExecutionResult`

The acceptance seams are the direct workflow, deterministic structural spec sanity, deterministic ambiguity resolution, observation-backed verification, and the public policy-broker invocation boundary. Tests do not require an implementation layout beyond the approved modules and shared interfaces.

## Benchmark definition

- Unit: one execution case in an isolated temporary filesystem.
- Eligible execution population: the five cases in `benchmarks/cases/m0/file_exists.json`.
- Required execution-case pass rate: 5/5 (100%).
- Required acceptance checks: 21/21 across workflow, false-completion, spec-sanity, scope, intent, and broker contracts.
- False Completion Rate: 0/5; a result without current critical evidence must never be `VERIFIED`.
- Critical Evidence Coverage: 1/1 (100%) for the verified positive case, with evidence linked to criterion `file-exists`.
- Policy Decision Coverage: 100% of protected observation invocations are evaluated by a recording policy test seam before adapter execution; durable provenance is deferred to audit/event persistence.
- Denial integrity: zero denied or out-of-scope requests reach the registered adapter.
- Spec sanity: all seven structural finding codes are detected without semantic string heuristics or model calls.
- Ambiguity policy: all six decision-table cases resolve to their specified outcomes.

M0 passes only when the complete acceptance suite passes and every threshold above is met. Import errors, skipped eligible cases, missing evidence, or an unrecorded policy decision fail the gate.

## Expected red state — Task 1

Canonical command for this environment:

```text
python3 -m unittest discover -s tests/acceptance/m0 -v
```

Expected before runtime code exists: test discovery imports each acceptance module, every module fails to import the absent `pao` package, zero acceptance tests execute, and the command exits nonzero. This is the committed red contract for Task 1; no runtime package is created in this task.

### Recorded result

On 2026-08-27, the canonical command under Python 3.14.6 produced the intended runtime-absent red state:

- Exit status: `1`.
- Discovered modules: 6.
- Executed test methods: 0; imports fail before method discovery.
- Import errors: 6/6, each `ModuleNotFoundError: No module named 'pao'`.
- Result: `FAILED (errors=6)`.

This is the expected Task 1 failure. Milestone commands use the available `python3` executable and do not require a `python` alias.

## Recorded M0 gate — Task 4

On 2026-08-28, the completed deterministic vertical slice passed the canonical M0 gate under Python 3.14.6:

- Acceptance checks: 21/21 passed; all test methods executed with no import failures or skips.
- Eligible execution cases: 5/5 passed.
- False completions: 0/5.
- Critical evidence coverage: 1/1 for the verified positive case; the evidence is linked to criterion `file-exists` and its exact observable condition.
- Policy-decision coverage: 3/3 protected invocations in the eligible execution cases received a policy decision before adapter execution. The two false-completion cases perform no protected invocation.
- Denied adapter invocations: 0.
- Structural sanity cases: 7/7 passed.
- Ambiguity decision-table cases: 6/6 passed.

Focused and regression results:

- Condition/evidence bridge: 8/8 passed.
- Filesystem observation adapter: 3/3 passed.
- CLI result surface: 2/2 passed.
- Core unit regression: 71/71 passed.
- Adapter unit regression: 3/3 passed.

The M0 milestone gate passes. Broker grant hardening, mutation, persistence, workers, and later-milestone adapters remain unimplemented by design.
