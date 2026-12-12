# R1-C156 — publishing a graph after Git exits

Design and acceptance recorded 2026-12-12 before the product change.
[Incident](../../gaps/post_commit_publication_2026-12-12.md).

## Reproduction

On Linux, Git starts in a new session in a disposable repository. A control
commit publishes through the 0.0.55 wheel's v9 hook. During a second commit
a gate holds the build. After Git exits, the experiment kills only the
fixture's original Git process group and releases the build. The v9
supervisor died, the build exited 0 in its own group and both staging
files changed. The live pair and completion log stayed byte-identical.
This reproduces the symptom. The historical process exit on the affected
machine was not recorded.

## Decisions

- D1. Keep the existing asynchronous default. Put the background supervisor
  in its own process group before returning from the hook. Keep explicit
  supervisor cancellation and cleanup. Runners that clean up an entire
  session or job need foreground mode or a separate build job.
- D2. Read `git config --local codemap.hookMode` at hook invocation.
  Accept `background`, `foreground` and `off`. Unset means background.
  Off and invalid settings cannot start a build or index. Foreground waits
  for publication and diagnostics before Git returns. Keep this machine
  choice out of tracked project settings. Do not remove or edit foreign
  hooks. Older templates require an update. Disabling does not cancel
  existing work. `--no-hook` concerns installation.
- D3. Serialize writers with flock. A commit during a pass requests a
  follow-up without losing a request on lock handoff. Keep the last good
  pair if the build fails. Publish metadata before the graph and only
  signal success after publication. Record start and outcome, distinguish
  index failure, expose unfinished work and avoid promoting stale staging
  files. Two file renames are not a single transaction. Preserve the
  reader's existing mismatch checks.
- D4. Show the local setting in devkit status, distinguish the requested
  mode from an absent or outdated hook, and provide actionable recovery.
  No new graph schema, MCP answer format or automatic remote execution.
  Devkit template revision advances with its digest.

The initial MCP impact check used a behind graph. It reported the CLI
dispatcher for `install.init`, `update` and `status`, the init-to-update
path and R1-C108 coverage. Recheck on a fresh graph. Git dispatches the
template externally, so exercise actual commits too.

## Acceptance

| ID | Evidence required |
| --- | --- |
| H1 | Reproduce group cleanup on the published wheel. Show normal publication and a surviving supervisor on the candidate. Confirm foreground waits for the real build. |
| H2 | Off and invalid modes run no build or index, including with a forced full rebuild. An ordinary update preserves the local setting and foreign hooks. Status describes actual limitations. |
| H3 | A failed build keeps the live pair unchanged. Missing output and index failure are visible. A second commit during a gated pass results in a serialized follow-up. |
| H4 | A real resident MCP STDIO session with `--watch` serves the new symbol and current scope after publication. Verify no reload on failure. |
| H5 | Verify template digest and CLI compatibility, focused and full pytest, strict architecture check and diff review in the agreed m99 slots. Restore the working graph from that host with the local post-commit build off. |

## Evidence

The [process and MCP replays](../../research/bench/r1c156/README.md)
cover H1 and H4. H2 and H3 have targeted tests in
[test_r1c156_hook.py](../../tests/test_r1c156_hook.py) and
[test_r1c156_status.py](../../tests/test_r1c156_status.py).
The migration check used the published v9 hook and the candidate updater
without forcing replacement. The requested mode stayed off. A real commit
with `CODEMAP_FULL=1` created no graph, lock, queue, build log or index.
The targeted run passed 139 checks. The full Python 3.12.16 run passed
1,657 tests and skipped the optional ccc, readtags and scip checks.
