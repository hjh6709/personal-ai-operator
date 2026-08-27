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
- Policy Decision Coverage: 100% of protected observation invocations have a recorded decision before adapter execution.
- Denial integrity: zero denied or out-of-scope requests reach the registered adapter.
- Spec sanity: all seven structural finding codes are detected without semantic string heuristics or model calls.
- Ambiguity policy: all six decision-table cases resolve to their specified outcomes.

M0 passes only when the complete acceptance suite passes and every threshold above is met. Import errors, skipped eligible cases, missing evidence, or an unrecorded policy decision fail the gate.

## Expected red state — Task 1

Command required by the approved plan:

```text
python -m unittest discover -s tests/acceptance/m0 -v
```

Expected before runtime code exists: test discovery imports each acceptance module, every module fails to import the absent `pao` package, zero acceptance tests execute, and the command exits nonzero. This is the committed red contract for Task 1; no runtime package is created in this task.

### Recorded result

On 2026-08-27, the exact planned command exited `127` before discovery because this host does not provide a `python` executable:

```text
zsh:1: command not found: python
```

The host provides Python 3.14.6 as `python3`. Running the equivalent discovery command:

```text
python3 -m unittest discover -s tests/acceptance/m0 -v
```

produced the intended runtime-absent red state:

- Exit status: `1`.
- Discovered modules: 6.
- Executed test methods: 0; imports fail before method discovery.
- Import errors: 6/6, each `ModuleNotFoundError: No module named 'pao'`.
- Result: `FAILED (errors=6)`.

This is the expected Task 1 failure. The missing `python` alias is a command portability issue in the plan, not a product-test failure; future milestone commands must use an available Python 3.12+ interpreter or establish the alias explicitly.
