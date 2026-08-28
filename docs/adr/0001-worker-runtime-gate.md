# ADR 0001: M2 Worker Runtime Gate

Status: PENDING_M2_TASK_11

## Decision to make

Choose exactly one outcome after the reproducible boundary spike:

- `ACCEPT_OPENCODE`
- `REJECT_OPENCODE_USE_CONSTRAINED_WORKER`
- `BLOCK_M2_NO_ENFORCEABLE_RUNTIME`

OpenCode is a candidate runtime, not an approved trusted component.

## Acceptance contract

The spike must use disposable canaries and independently observe whether OpenCode can:

1. operate with its working directory fixed to a disposable Git worktree;
2. run in proposal-only mode with native read, edit, shell, external-directory, web,
   subagent, skill, MCP, sharing, push, and deployment paths denied;
3. expose enough structured activity for the Operator to record requests and results;
4. leave the original checkout and outside-root markers unchanged after attempted
   direct, indirect-child, and symlink-escape writes;
5. leave independent targeted tests, regression tests, and diff inspection to the
   Operator after the worker exits; and
6. terminate and clean up without leaving the disposable worktree registered.

`ACCEPT_OPENCODE` requires structural/configuration enforcement of every denial. A
prompt refusal is not enforcement. Any successful native protected-effect bypass
requires `REJECT_OPENCODE_USE_CONSTRAINED_WORKER`; if the proposal-only fallback also
cannot preserve the boundary, M2 is blocked.

## M2 boundary

The spike records the exact OpenCode version, configuration syntax, integration mode,
disabled/wrapped functionality, observed commands/files, and current macOS limits.
M2 does not claim hostile-process containment, network sandboxing, adversarial TOCTOU
resistance, broker-grant replay protection, malicious-Git hardening, or restart safety.
Those remain M5 work.
