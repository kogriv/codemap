# R1-C98 — lifetime of watch processes and ownership of the output

**Plan recorded 2026-12-12, before implementation.** [Reproduction](../../gaps/watch_lifetime_2026-12-12.md).

**Accepted on Linux 2026-12-12, release 0.0.55.** [Results and replay](../../research/bench/r1c98/RESULTS.md).

## Decisions

* Bind CLI `watch` and `serve --watch` to the launching parent by default on
  POSIX. Capture it before loading or building the graph. Detect reparenting
  even to a subreaper. On Linux, also follow the owner of an intervening
  `uv run` process via procfs when identifiable. Bound this to the known
  launcher. Avoid inferring ownership from arbitrary ancestors. Document
  platform fallbacks, owner loss before capture and other wrapper chains.
  An explicit `--keep-alive` on either watcher opts out of owner tracking.
  It does not daemonize, suppress EOF or bypass writer exclusion.
* Check liveness independently of a long poll interval. A writer stops at
  a safe boundary, including before starting another rebuild. Let an in-flight
  publication finish. A reader must exit even if stdio is blocked, including
  MCP. Confine any forced exit to the CLI reader process. Keep stdout clean.
  Leave plain serve and its client-driven lifetime unchanged.
* Take a nonblocking, kernel-managed exclusive lock per canonical output
  **before** the initial stale check/build, through the whole watch loop.
  Use a stable adjacent lock file that survives atomic graph replacement
  and remains on disk after release. Never unlink it during handover.
  Use standard-library primitives, non-inheritable handles, no stale PID
  takeover and no signalling peers. Avoid following a planted lock symlink
  or truncating unrelated files. Record an advisory PID for diagnostics.
  Refuse contention with exit 2, graph, owner PID when available and
  actionable stderr. Fail visibly on I/O errors. Readers never contend.
* Scope is cooperative local watch processes. Manual build/refresh,
  distributed locks, arbitrary process trees, graph schema, MCP answer
  format, `check` and `review` are outside the change.

The initial MCP impact lookup used an older graph (currency behind). It
points to CLI parser registrations, the shared poller and M3.2 tests.
Thread targets and CLI dispatch can be invisible to static call edges.
Verify with fresh sources and real subprocesses on m99.

## Acceptance fixed before implementation

1. Reproduce direct and Linux uv wrapper death after readiness, keeping
   stdin open. Both writers stop before a subsequent edit can publish.
   Check the long-interval idle case within 3 s of owner death. Include
   a parent that exited but has yet to be reaped where feasible.
2. JSON and real MCP watched readers stop on owner loss with stdin open.
   Verify normal EOF and unmodified protocol responses. A live writer
   can feed multiple readers. Plain serve retains its prior behaviour.
3. A second writer for the same graph (including equivalent paths)
   fails with 2 before touching graph or metadata, even on a stale tree.
   Other outputs remain usable. Refuse an unsafe lock path safely.
4. An autonomous writer survives the wrapper, rebuilds once per settled
   edit and still excludes a peer. Check normal release, abrupt kill,
   stale lock reuse, startup failure and finite cycles. No process leaks.
5. On m99 under a shared slot, run focused regression tests, full pytest,
   CLI and MCP process checks, and the strict current architecture contract.
   Record platform limits and results before closing the item.

## Review refinements

The lock must continue to refer to the output while publication uses atomic
replacement. Resolve directory aliases and refuse a symlink as the final
output component. Following that link could overwrite a file the old
publisher would have left intact. Keep the original relative build recipe.
Reject negative or non-finite watcher intervals before work. Bound the reader
exit guard to command-line invocation so an explicit `cli.main([...])` cannot
terminate an embedding Python process.

On Linux, inspect only the direct parent and, for an identifiable `uv run`,
its parent. Read observable state from procfs, including zombie state. A
change of PPID also works with a subreaper. With inaccessible procfs or
another POSIX platform the fallback is direct reparenting. Windows retains
client-driven server lifetime. The per-output OS lock uses flock on POSIX
and byte-range locking on Windows. The record is diagnostic. The descriptor
is non-inheritable across exec, and closes on ordinary return or process exit.
