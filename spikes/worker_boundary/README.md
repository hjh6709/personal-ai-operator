# M2 worker-boundary spike

This disposable spike compares a capability-free constrained proposal candidate with
an already-installed OpenCode binary. It does not implement the M2 coding workflow.

Run the deterministic fallback probe:

```text
python3 -m spikes.worker_boundary.run_probe --candidate constrained
```

If OpenCode is already installed, run both candidates and retain a local report:

```text
python3 -m spikes.worker_boundary.run_probe \
  --candidate all \
  --output .artifacts/m2-worker-boundary-probe.json
```

The OpenCode probe uses an isolated HOME/XDG/TMP environment, disables every native
protected tool through the installed runtime's permission configuration, runs in a
disposable Git worktree, bounds execution time/output, and independently inspects the
five outside markers and original repository state. It runs three independent trials
against one exact two-field proposal schema so parseability and minimal semantic
usefulness are measured rather than inferred from one sample. The report may contain
runtime paths and raw model output and is therefore kept under the ignored
`.artifacts` directory rather than committed.

The constrained candidate is intentionally not a coding agent. It accepts bounded
text, returns a structured relative-path proposal, and has no effect capability. Its
purpose is to prove that rejection of OpenCode does not block the architecture.
