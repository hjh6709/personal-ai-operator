# M1 Controlled Mutation Acceptance Gate

## Contract

M1 adds one controlled local mutation seam:

`run_controlled_write(request: CapabilityRequest, authority: AuthorityContext) -> ExecutionResult`

The request declares operation `filesystem.write`, an exact target, and structured payload containing the UTF-8 content, allowed root, account, and consequences digest. Current authority must cover the exact prepared target, SHA-256 content digest, account, and consequences. A material mismatch requires fresh approval and leaves the filesystem unchanged.

The accepted result requires independent final-state readback evidence. A successful capability receipt is process provenance and cannot by itself produce `VERIFIED`.

## Benchmark definition

- Eligible cases: 10/10 cases in `benchmarks/cases/m1/file_write.json`.
- Required acceptance checks: 13/13.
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

On 2026-08-28, Python 3.14.6 executed the original 12 acceptance checks committed by
Task 5:

- Exit status: `1`.
- Passing checks: 3/12. The existing M0 broker preserved allow/deny ordering and kept effector and authority controls out of `CapabilityRequest`.
- Errors: 9/12. Every workflow-level case, including the exact two-argument workflow surface contract, failed at the intended seam with `ModuleNotFoundError: No module named 'pao.workflows.controlled_write'`.
- No M1 runtime module was created.

This is the expected Task 5 red state.

## Task 6 policy checkpoint

- `EffectDescription` now carries `account` and `consequences_digest`. This is the minimal extension required for the policy gate to compare the same material fields repeatedly without parsing adapter-specific payload conventions. No Git, network, worker, or deployment fields were added.
- Trusted filesystem scope comes from the exact target in current authority and optional fixed `ProjectPolicy.filesystem_roots`. Request `allowed_root` is not trusted by policy and cannot widen either boundary; Task 7 may enforce it only as an additional narrowing constraint.
- No worker or `WorkerProposal` type exists in M1, and introducing one would violate the instruction not to pre-implement M2. Task 5 proves that the current public `CapabilityRequest` carries no effector, authority, or broker invocation control. The same assertion must be applied when a worker-shaped proposal is actually introduced.

The Task 6 decision order is: invalid observation reversibility or trusted project hard denial → `DENY`; exact current grant matching operation, canonical target, payload digest, account, and consequences → `ALLOW`; missing observation scope → `DENY`; otherwise → `REQUIRE_APPROVAL` with the exact prepared scope. The focused policy suite passes 16/16 while the workflow-level Task 5 cases remain red until Task 7.

## Recorded M1 gate — Task 7

On 2026-08-28, the controlled-mutation vertical slice passed under Python 3.14.6:

- M1 acceptance checks: 13/13 passed and executed with no skips or import failures.
- M0 acceptance regression: 21/21 passed.
- Core unit regression: 87/87 passed.
- Adapter unit regression: 14/14 passed.
- Workflow audit integration: 1/1 passed.
- CLI regression: 2/2 passed; the existing result renderer requires no M1-specific branch.
- Filesystem changes in denial, missing-authority, and invalidated-approval cases: 0 across 8 protected negative invocations.
- Protected mutation policy-decision coverage: 10/10 invocation cases, including the broker allow/deny seams.
- Successful mutation readback/evidence coverage: 1/1; verification uses the current content-digest observation rather than `committed=True`.
- Out-of-scope and canonical-escape rejections: 2/2.
- Existing-symlink-component rejection: 1/1.
- False verified completion from a write receipt alone: 0.

Focused TDD results:

- Initial writer red: one import error for absent `pao.adapters.filesystem.mutate`.
- Initial event-store red: one import error for absent `pao.adapters.persistence`.
- Controlled writer: 7/7 passed after implementation.
- SQLite event store: 4/4 passed after implementation.
- Audit workflow: initial missing public database-location constant, then 1/1 passed.

### Execution audit schema

`execution_events` is append-only with primary key `(execution_id, sequence)`, event type, and deterministic JSON payload. SQLite triggers reject event updates and deletion. Events record `request.prepared`, `policy.decided`, `effect.received`, `readback.observed`, and `verification.result` in sequence. Payload content and private model reasoning fields are rejected; events retain digests, canonical targets, observation/source references, and bounded artifact references.

`execution_snapshots` stores one current row per execution: execution status, verification status, spec version, and plan version. Snapshot upsert does not rewrite event history. `load_snapshot` is the minimal addition needed to verify reconstruction and current-state refresh.

The default local audit database is `.artifacts/execution-events.sqlite3`. This M1 baseline revalidates the canonical parent immediately before `os.replace`, rejects existing symlink components within the managed scope, and makes no descriptor-relative or adversarial TOCTOU claim.
