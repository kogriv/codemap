# Incremental rebuild

A full **deep** extract of a large package is dominated by the jedi type-inference
tier — on bquant, ~93s of a ~97s build. Almost none of that work is needed after a
small edit. `codemap build --incremental` recomputes only the modules that changed
(and the few that depend on them) and splices the rest from the previous graph.

```bash
codemap build ./pkg -o graph.json --deep              # first build (full)
# … edit a couple of files …
codemap build ./pkg -o graph.json --deep --incremental
# [incremental] incremental: 2 module(s) recomputed
```

On bquant a one-file deep edit rebuilds in **~5s instead of ~60s** (~12×). Requires the
prior `graph.json` and its `graph.json.meta.json` sidecar (written automatically by any
`--out` build — it carries the M19.A input scope manifest); without them, or on a
different target, it falls back to a full build.

**`--incremental --repeat N` samples N times everywhere the chain samples at all** (R1-C47):
the base build, the fallback full build a large change forces, and the recompute of the
modules each tick touched — N fresh interpreters restricted to those modules, merged, then
spliced as usual. N is a property of the chain: the graph records it
(`provenance.samples.runs`) and a request with a different N restarts the chain from a full
build (`mode: full`, `reason: samples-changed`), so every `extras.seen` in the graph means
"k of the same N". `watch --repeat N` does the same on every build the loop makes.

Why this and not a periodic full rebuild: twenty real commits replayed as incremental ticks
against a fresh `--repeat 3` build of each — a chain with a `--repeat 3` base missed 6
edge-ticks, the same chain with a full `--repeat 3` every fifth tick missed 10, a chain with
a single-sample base missed 16 (and the edge its base lost at tick 0 was still missing at
tick 20). Every miss traced to a single jedi sample somewhere in the chain; none to age
([measurement](../gaps/incremental_chain_replay_2026-09-04.md)).

## How it works

The build splits cleanly by cost:

- **Cheap, whole, always fresh** — griffe load, definition nodes, structural edges
  (contains / imports / inherits / decorated_by / export), registry dispatch, family
  links, string-key dataflow. ~4s total, so it's simply redone every time and is
  therefore always correct.
- **Expensive, per-module** — the two jedi-sensitive passes (`calls` resolution and
  `accesses` resolution). These run only on the **affected** modules; the rest are
  spliced (their `calls`/`accesses` edges and per-function `calls`/`control`/
  `complexity`/`attr_access` extras) from the old graph.

**Affected modules** = the changed / added / removed modules, plus any module that
freshly imports a changed/added one, plus any module whose old behavioral edge pointed
into a changed/removed one. That covers fast-tier staleness (a renamed symbol an
importer resolves) and deep-tier staleness (jedi reaching a changed target). When the
affected set reaches half the package a full rebuild is cheaper and certainly correct,
so the build falls back to it (reported as `mode: full`).

**Repo-scoped graphs** (`--consumer` / `--docs`, R1-C86). The core is updated as above.
The consumer and doc scans are deterministic `ast` passes (~6 s on bquant), so they rerun in full on the updated
core, followed by the Protocol fan-out. The fast parity tests cover core, consumer and doc edits, and module
addition and removal. A consumer- or doc-only edit leaves the core `unchanged` and still scans the consumer
and doc roots. The source watcher with consumers uses the same build path.

**Where the package sits** (R1-C86 D0). In a git tree the scope's paths are relative to the repository root.
A package below it (`research/shared`, `src/pkg`) is mapped from there. Up to and including 0.0.33, such a package's edits
were not seen at all: the build said `unchanged` and kept the old graph.

## Guarantees

- **Fast tier: parity with a full build.** The edit, add and remove fixtures check parity
  with `codemap build`. The earlier bquant check found zero differences across 7437 edges.
  In 0.0.48, incremental build can drop `annotated-field` calls from unaffected modules.
  Use a full build when assessing calls through annotated fields on this version.
  [R1-C149](https://github.com/kogriv/codemap/issues/26).
- **Deep tier: cheaper, and weaker in a way the fast tier is not.** The splice itself is
  exact — proven byte-identical on a controlled fixture — and it is ~12× faster. But
  jedi's bounded type inference is not stable across processes, so *two full `--deep`
  builds of an unchanged tree already differ* from each other by a handful of deep-only
  edges, and the splice does something with that noise a full build does not.

  **Corrected 2026-09-02 (R1-C43):** this bullet used to end *"it introduces no divergence
  of its own"*. Measured, and that is wrong twice:

  - **The sample is frozen, not resampled.** An edge jedi missed in the old build is
    copied forward verbatim. Starting from a graph missing one real `accesses` edge, five
    consecutive incremental builds recovered it **0 times**; full builds of the very same
    tree recovered it **5 of 5**. The usual remedy for tier noise — *build again and see
    whether the edge is still gone* — therefore does nothing here.
  - **The miss defends itself.** The rule that would recompute the module reads the *old*
    graph, so a missing edge is a missing reason to recompute. Editing the module that
    owns the target left the writing module unaffected when the edge was absent, and
    affected when it was present: same edit, same tree, same tool.

  - **What a recomputed module gives you is a full build's answer.** Measured 2026-09-03
    over 24 paired samples, each arm reading the same tree state: a module that lands in
    the affected set resolves exactly as well as it does in a full build (best state 5 of
    24 on both sides, sign test `p = 1.000`). So the weakness above is precisely located —
    it is in the modules the build *skips*, not in the ones it redoes. An earlier reading
    of this suggested otherwise and was retracted: that sample had been collected through
    the very rule described in the previous bullet, which only observes runs where the
    edge is still present.

  This is structural rather than an oversight — `unresolved` means *we do not know where
  the edge went*, so that set cannot be indexed by the changed module, which is exactly
  what the rule needs. What the tool does about it today is **say so**: such a graph
  carries `provenance.incremental: true` and a `note` wherever it is presented, and every
  op that reads an edge class the splice copies adds a second reason to its `epistemic`
  block naming the splice. `--repeat N` (above) narrows the misses that come from single
  sampling; nothing narrows the skipped module itself, and that is where BACKLOG R1-C43
  closed (2026-10-15).
  [Measurement](../gaps/incremental_noise_persistence_2026-09-02.md).

  **So:** if you need a deep graph to reason about *absence* — "nothing calls this", "this
  field has no writers" — build it fully. The fast/structural layers are fully
  deterministic and none of the above touches them.

  **Corrected 2026-09-02 (R1-C42):** this bullet used to attribute the variance to jedi's
  cache warmth. Measured and refuted — a cold `XDG_CACHE_HOME` per build flips just as
  often (5 of 10). The cause is jedi's per-script execution budget: an inference that runs
  out of it returns nothing, and nothing reads as `unresolved`. Five external explanations,
  cache warmth among them, were tested at ten runs each and refuted — see
  [provenance.md](provenance.md#the-deep-tier-is-not-byte-stable) and the
  [measurement](../gaps/deep_tier_nondeterminism_2026-09-02.md).
- **No-op reuses the core extraction.** `mode: unchanged` means zero core modules
  were recomputed. The CLI can still rescan consumer and doc roots and write the
  graph and sidecar. The source watcher checks the scope before invoking a build.
- **…but only when the *builder* is unchanged too** (R1-C25). The source tree is not the
  only input: the same source read by a different extractor is a different graph. Before
  looking at the tree, `update_graph` compares the graph's recorded tool identity and tier
  (see [provenance.md](provenance.md)) against the running one, and falls back to a **full**
  rebuild when they differ (`mode: full`, `reason: builder-changed`). A graph built before
  schema 0.12 records no provenance and counts as a different builder — the conservative
  direction: a needless full rebuild costs a minute, a silently stale graph costs a wrong
  answer.
- **Scope-driven.** Change detection is the content-hash scope manifest (`codemap
  scope`), not mtimes — a touched-but-unchanged file triggers nothing.

### Replacing a graph file: move its sidecar with it

`graph.json.meta.json` is the incremental baseline: the next `--incremental` build diffs the tree against
`meta.scope`, not against the graph. A loop that builds into `graph.next.json` and moves it into place moves
`graph.next.json.meta.json` with it. Since 0.0.36 (R1-C92) a pair that does not belong together is detected:
the sidecar's `scope.scope_id` differs from the graph's `provenance.scope_id`. The build then runs in full and
says so, `[incremental] full: 0 module(s) recomputed (the sidecar describes another build than the graph)`.
`currency` ignores such a sidecar and checks from the graph's own roots. Before that, a graph left beside a
newer sidecar missed every edit between the two and still reported `incremental`.

The devkit hook records the destination graph as the replay output when building into
its staging file. Once the pair is published, `codemap refresh` accepts the recorded
recipe at the final path. Run `codemap devkit update` to install the updated hook.

Every full build inside `--incremental` now prints its reason in the same way, including a different codemap
version, tier or sample count.

## Serving a fresh graph without a restart

A long-lived `codemap serve` (or `serve --mcp`) caches the graph it loaded at start.
For `source`, the server also snapshots the verified file hashes from the matching
sidecar. It compares the bytes it is about to return against the recorded hash. An
older artifact without verified hashes still returns coordinates, with
`result.status: unverified`; rebuild and reload it to get verified code. If the file
changes before the graph is refreshed, `result.status: behind` withholds the code
even while the envelope's broader currency check is cached.
After you rebuild the artifact, tell the server to pick it up:

```bash
codemap build ./pkg -o graph.json --deep --incremental   # ~5s
# then, in the running server session:
#   reload            # serve op / MCP tool → swaps in the new graph.json
```

`stats.freshness` describes the graph **actually being served**: if the on-disk artifact
was rebuilt after the server loaded it, freshness is flagged `stale: true` with the
on-disk build time and a "call `reload`" reason — a served snapshot is never labelled
fresh while it's behind the file (issue #3). `reload` returns before/after counts so you
can see what changed. Together, `build --incremental` + `reload` are the manual form of
the loop below: rebuild fast, pick up without restarting.

### Every answer says which tree it is about

`freshness` is about time: when the served graph was built, and whether the file on disk is newer. It cannot
tell whether the **source tree** moved since. A graph can be an hour old and exact, or a minute old and
behind. Since 0.0.33, every served answer (each MCP tool and each `serve` op) carries `currency`. It is the
check `check --graph` makes (R1-C70): the served graph's input identity compared with the tree now.

```
"currency": {"status": "behind", "added": 0, "changed": 3, "removed": 0,
             "hint": "… rebuild it, then `reload` …", "checked_seconds_ago": 4}
```

`current`, `behind` or `unknown` (always with a `reason`; a `serve --build` server has no recipe to compare
against). The check walks the tree, 40–110 ms on the repos measured, so it is reused for `--currency-ttl`
seconds (default 10; `0` checks on every call), and `checked_seconds_ago` says how old it is. `reload` checks
afresh. A cold CLI read of a graph that is behind (`codemap query … --graph`) prints one `[warning]` line on
stderr. `check` has its own currency line (R1-C85).

A graph built on another machine has a recipe whose directory does not exist here. Since 0.0.34 it is checked
from its own recorded roots (`provenance.roots`) under the current directory, or `--source-root`; `via` says
which way the check went. If even that is impossible, a cold CLI read prints one `[note] could not check …`
with the reason (R1-C90).

## The automatic loop

Two commands, composed by the shell, each doing one half (M3.2):

```bash
codemap watch ./pkg -o graph.json &            # source   → artifact
codemap serve --graph graph.json --watch       # artifact → memory
```

Measured, save to answerable, at the defaults (1 s poll, 2 s rebuild debounce, 0.5 s reload
debounce):

| tree | save → answerable | of which rebuild |
|---|---|---|
| a real 90-file package, fast tier | **8.1–8.7 s** | 4.3 s (9 modules recomputed; cold build 6.8 s) |
| a 2-file toy | ~4–5 s (1.11 s at `--interval 0.3 --debounce 0.3`) | ~0.05 s |

Since **M3.2-f1** the rebuild debounce is **adaptive**: a change of at most two files — one save, or a
module and its test — settles on `--quick-debounce` (0.3 s) instead of the full `--debounce` (2 s), while a
burst still coalesces on the full window. The size comes from `diff_scopes`, the same comparison the build
uses, so there is no second notion of "how much changed"; when the size cannot be computed the **full**
window applies, because the fast path is taken only when the change is known to be small. Taken from the
peer measured in [research/tools/codegraph.md](../research/tools/codegraph.md), which is why its
save→answerable was 0.33 s rather than the 2 s its headline debounce implies.

_The table above predates that, and is not re-stated here: on this machine whole-build timings vary by
±30% run to run, which is wider than the change. What is verified is the deterministic part — with a
one-file change the loop acts on the tick after it notices, instead of waiting three (`tests/test_m32_watch.py`)._

Two different things dominate, and it is worth knowing which is which. On a toy it is all
**debounce**, and that is deliberate: an editor that saves on every keystroke, a `git
checkout` touching three hundred files, or a formatter sweeping a directory should be **one**
rebuild, and acting mid-flight would rebuild a tree that no longer exists by the time the
build lands. On anything real it is the **rebuild** — so tightening the knobs stops helping
around the 4 s mark, and that floor, not the polling, is what would have to move.

Worth knowing before relying on it:

- **The build's own notion of change.** The watcher polls `resolve_scope` and compares
  `scope_id` — the same manifest a build records in its sidecar. No second include list to
  drift apart, and content hashes rather than mtimes, so `touch` is not a rebuild and a
  revert to identical bytes is not one either.
- **A new file counts before you `git add` it (0.0.8).** Until then git-mode enumeration
  listed only the tracked set, so a module you had just written was read by the extractor
  and absent from the identity: `--incremental` answered `unchanged: 0 module(s)
  recomputed` over a file that had grown a new symbol, and the watcher had nothing to
  react to. A file your `.gitignore` excludes still does not enter the manifest — the graph
  now says so out loud instead (see
  [provenance.md](provenance.md#when-the-manifest-and-the-graph-disagree-about-the-input)).
- **Polling, not inotify** — native file events would mean a dependency. The cost is one
  full scope resolve per interval: **median 50 ms** for a 292-file, 4.7 MB tree (~5% of a
  core at the 1 s default). Raise `--interval` on a much larger tree.
- **Split on purpose.** The rebuild does not run inside the resident server: extraction
  there would compete with the queries the server exists to answer, and a crashing rebuild
  would take the server down with it. Either half also runs alone — `watch` keeps a graph
  current for CI or for cold `codemap query`; `serve --watch` follows *any* external
  rebuild, including one you type by hand.
- **It catches up at startup.** A watcher started over a graph whose recorded `scope_id`
  no longer matches the tree rebuilds immediately instead of waiting for the next edit; an
  unreadable sidecar counts as stale, because "I cannot tell" must not resolve to "it is
  fine". A graph that is already current is left alone.
- **A broken tree gets an honest graph, not a stale one.** Save a syntax error and the
  rebuild proceeds: the module's symbols drop out and the diagnostic says *"1 input file(s)
  produced no module (1 syntax) — anything those files define is missing, not absent"*.
  Withholding it would serve a symbol table for source that no longer exists, unmarked.
  The next save that parses restores it.
- **A failed act is retried, never recorded as done.** If a reload catches a half-written
  file, the watcher does not advance its baseline — a server quietly answering from the old
  graph while believing it is current is exactly the staleness issue #3 removed. Build
  failures are reported once per tree version, so a broken tree does not spam.

### Watch lifetime and locks

On POSIX, `codemap watch` and `codemap serve --watch` (including MCP) follow
the lifetime of the parent they see at startup. A writer can finish a build
already in progress. A watched server can exit during a request, even with its
input pipe open. Plain `serve` still follows the client connection.

If a launcher deliberately starts a long-lived writer and then exits, use
`codemap watch ./pkg -o graph.json --keep-alive`. The same option works with
`serve --watch`. It only disables the owner check. Run your own supervisor
for background operation and keep the server's stdin open. EOF still stops it.

Linux also checks the parent of an intervening `uv run` when procfs exposes
that launcher. Other wrappers should stay alive or use `exec` to replace
themselves. A parent already gone at startup cannot be identified. Windows
uses the writer lock and normal process or connection lifetime.

Each writer holds a local OS lock on `<graph>.watch.lock` across rebuilds.
A second writer exits with status 2 and reports the owner PID when available.
Stop the existing writer or choose another output. The file stays in place
after exit, including a crash. Its PID alone cannot tell you whether the lock
is held. Leave it in place so every writer sees the same lock. Multiple readers
can follow the graph. Coordinate manual `build`, `refresh` and older versions
separately because they do not participate in this lock.

Use the actual graph file for `-o`. A symlink in the final component is
refused to protect its target. A directory alias and the original directory
share the same lock. Keep the directory path stable while the writer runs.
