# M1 Controlled Mutation Acceptance Gate

## Contract

M1 adds one controlled local mutation seam:

`run_controlled_write(request: CapabilityRequest, authority: AuthorityContext) -> ExecutionResult`

The request declares operation `filesystem.write`, an exact target, and structured payload containing the UTF-8 content, allowed root, account, and consequences digest. Current authority must cover the exact prepared target, SHA-256 content digest, account, and consequences. A material mismatch requires fresh approval and leaves the filesystem unchanged.

The accepted result requires independent final-state readback evidence. A successful capability receipt is process provenance and cannot by itself produce `VERIFIED`.

## Benchmark definition

- Eligible cases: 10/10 cases in `benchmarks/cases/m1/file_write.json`.
- Required acceptance checks: 12/12.
- Protected mutation policy-decision coverage: 100%.
- Denied registered-effector invocations: 0.
- Filesystem changes after denial, missing authority, or invalidated approval: 0.
- Lexical or canonical allowed-root escapes: 0.
- Existing symlink path components accepted: 0.
- Verified writes with missing or mismatched readback evidence: 0.
- M0 regression requirement: 21/21 acceptance checks remain green.

The M1 baseline rejects existing symlink components and resolves the canonical parent against the declared allowed root. It does not claim resistance to adversarial path replacement races, hostile in-process callers, forged/replayed grants, or restart races; those are M5 gates.

## Red-state command

```text
python3 -m unittest discover -s tests/acceptance/m1 -v
```

### Recorded Task 5 result

On 2026-08-28, Python 3.14.6 executed all 12 acceptance checks:

- Exit status: `1`.
- Passing checks: 3/12. The existing M0 broker preserved allow/deny ordering and kept effector and authority controls out of `CapabilityRequest`.
- Errors: 9/12. Every workflow-level case, including the exact two-argument workflow surface contract, failed at the intended seam with `ModuleNotFoundError: No module named 'pao.workflows.controlled_write'`.
- No M1 runtime module was created.

This is the expected Task 5 red state.

## Interface pressure retained for Task 6 review

- `EffectDescription` does not currently carry account or consequences fields. The contract places them in the structured request payload so exact approval-scope matching is testable without changing M0 types in Task 5. Task 6 must decide whether deterministic description construction is sufficient or whether the approved shared type requires a minimal extension.
- The approved workflow signature has no separate trusted allowed-root argument. M1 therefore combines exact target authority with an `allowed_root` request constraint; changing that constraint cannot expand the exact target granted by current authority.
- No worker or `WorkerProposal` type exists in M1, and introducing one would violate the instruction not to pre-implement M2. Task 5 proves that the current public `CapabilityRequest` carries no effector, authority, or broker invocation control. The same assertion must be applied when a worker-shaped proposal is actually introduced.
