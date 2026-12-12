# Changelog

All notable changes to codemap. Format loosely follows [Keep a Changelog](https://keepachangelog.com);
the graph JSON has its own `SCHEMA_VERSION` (`codemap/model.py`), noted per entry.

## [Unreleased]

## [0.0.57] - 2026-12-12

**MCP answer format 13**, graph schema **0.13**, devkit **v10** remain unchanged.
No graph rebuild or hook update is needed when upgrading from 0.0.56.

### Added
- **Project-scoped Codex usage** (R1-C157). Run
  `codemap devkit usage --source codex --root .` to count direct requests.
  The report lists possible MCP calls inside wrappers separately. With
  no direct observations the share is undefined. Claude Code remains the
  default. [Scope and limits](docs/devkit.md#codex-sessions).

## [0.0.56] - 2026-12-12

**MCP answer format 13**, graph schema **0.13**, devkit **v10**.
Existing graphs remain usable. Upgrade the managed hook in each clone.

### Changed
- **Rust module cycles in `advise`** (R1-C113). The catalogue now distinguishes
  import cycles from calls through qualified paths. Run `codemap advise --refresh`
  to update an existing cache. [Measurements](research/tools/_rust/r1c113/RESULTS.md).

### Fixed
- **Post-commit publication** (R1-C156, devkit v10). The background
  supervisor now runs in a separate process group from Git. A local
  `codemap.hookMode` setting can disable rebuilding or wait for publication.
  Run `codemap devkit update` with the new devkit and check the installed
  hook. Earlier templates ignore the setting. [Modes and migration](docs/devkit.md#choosing-how-commits-rebuild-the-graph).

## [0.0.55] - 2026-12-12

**MCP answer format 13**, graph schema **0.13**, devkit **v9** remain unchanged.
Restart watchers after upgrading. Existing graphs remain usable.

### Added
- **Measured Go recipes in `advise`** (R1-C154/R1-C155). The bundled catalogue
  covers navigation, package imports, CI import policies and diff analysis.
  [Tool comparisons](research/tools/_go_arch/TOOL_COMPARISON.md).

### Fixed
- **Watcher lifetime and duplicate writes** (R1-C98). On POSIX, `watch` and
  `serve --watch` stop when their launching parent disappears. Use
  `--keep-alive` to opt out. A second local `watch` for the same graph
  exits with status 2. Use the actual graph file for `-o` because a final
  symlink is refused. [Operation and limits](docs/incremental.md#watch-lifetime-and-locks).

## [0.0.54] - 2026-12-05

**MCP answer format 13**, graph schema **0.13**, devkit **v9**.

### Fixed
- **Direct calls through literal `getattr`** (R1-C152). The core extractor can infer
  a method target from an unshadowed builtin lookup on a source-verified same-module
  construction. The `literal-getattr` edge carries the outer call's arguments and
  participates in fast, deep, incremental and repeated builds. Rebuild affected
  graphs to collect the new route. [Acceptance](research/bench/r1c152/RESULTS.md).

## [0.0.53] - 2026-12-01

**MCP answer format 13**, graph schema **0.13**, devkit **v9**.

### Fixed
- **Same-name package imports in a repository-root build** (R1-C97). Absolute
  imports can reach a package with the same name as its outer repository
  directory. When the source spelling reaches two viable targets,
  the graph records both in an ambiguity diagnostic. Rebuild existing graphs
  to collect the corrected edges.
  [Design](docs/design/same_named_root_package.md) and [acceptance](research/bench/r1c97/RESULTS.md).

## [0.0.52] - 2026-12-01

**MCP answer format 13**, graph schema **0.13**, devkit **v9**.
Run a full repo-scoped build with the usual test consumer roots to collect the
new named-dispatch edges.

### Added
- **Named registry calls in test reachability** (R1-C107). In a full repo graph,
  `tests` and `covers` can follow a literal key to the handler on a source-verified
  registry instance. The heuristic route keeps registries separate and carries a
  confidence caveat. Rebuild the graph to collect the new edges.
  [Verification](research/bench/r1c107/RESULTS.md).

### Changed
- **Devkit v9** updates the test reachability guidance in the managed English and
  Russian instructions. Run `codemap devkit update` to install the new template.

## [0.0.51] - 2026-11-24

**MCP answer format 13**, graph schema **0.13**, devkit **v8**.
After upgrading, run a full `codemap build` without `--incremental` to populate
the new decorator and external-ancestor evidence.

### Fixed
- **Dead-code findings account for decorators and external ancestors** (R1-C106).
  Definite shadow findings omit earlier decorated definitions. A private override
  of a method verified in an external ancestor's source receives `medium` when
  it would otherwise receive `high`.
  Incremental builds also preserve bound-method references used by the report.
  [Verification](docs/design/registered_definitions_dead_code.md#verification-on-m99).

## [0.0.50] - 2026-11-24

**MCP answer format 13**, graph schema **0.13**, devkit **v8**.

### Changed
- **Faster ranking and seeded context packs** (R1-C150, R1-C151). PageRank prepares its
  traversal once per rank, and a seeded pack shares one projection across seed resolution,
  reachability and ranking. Rank scores and pack results match the previous implementation.
  [Comparison](research/bench/r1c131/RESULTS.md#r1-c150-and-r1-c151-results).

### Research
- **Ranking and context pack profile** (R1-C131). Measured `rank`, direct `pack` and
  MCP `pack` on three public graphs, and compared projection and rank-cache prototypes.
  [Results and raw data](research/bench/r1c131/RESULTS.md).

## [0.0.49] - 2026-11-24

**MCP answer format 13**, graph schema **0.13**, devkit **v8**.
Upgrade Codemap and run a full `codemap build` once to recover any calls lost by
incremental builds in `0.0.48`. Restart MCP after updating its environment.

### Fixed
- **Incremental builds preserve annotated-field calls** (R1-C149). Core extraction,
  incremental rebuilds and repeated deep samples share the same behavioral routes.
  [Issue #26](https://github.com/kogriv/codemap/issues/26).

### Research
- **Scalability benchmark** (R1-C130). Measured full and incremental builds, MCP STDIO
  latency and payload size, and idle watchers on three public projects with `codmap 0.0.48`.
  [Results and raw data](research/bench/r1c130/RESULTS.md). The fast parity control found
  [R1-C149](https://github.com/kogriv/codemap/issues/26), a loss of `annotated-field` edges during incremental builds.

## [0.0.48] - 2026-11-24

**MCP answer format 13**, graph schema **0.13**, devkit **v8**.
Upgrade the package in the environment that starts MCP and restart the server.
Run `codemap devkit update` for projects with the managed hook, then refresh the
graph to pick up the new call edges and verified file hashes.

### Changed
- **Fast calls through annotated constructor fields** (R1-C147). A direct call through
  an instance field assigned from an annotated same-module parameter can now resolve
  on fast. The `annotated-field` route is inferred. A resolved call removes the live
  private method from high-confidence dead-code candidates.
- **Devkit usage counts CLI calls** (R1-C148). The report shows separate MCP, CLI and
  grep totals and uses `(MCP + CLI) / (MCP + CLI + grep)` for the combined share.
- **MCP answer format 13** (R1-C137…C146). MCP advertises an output schema and sends the
  same JSON in `structuredContent` and the text block. Consumers should read `outcome` and
  `error_kind` for operation errors, missing symbols and refusals, and `result.ok` for
  an architecture verdict. Application errors now set MCP `isError`. Negative result
  limits are rejected and an uncapped result uses `limit.applied: null`. Add strict
  `check(require_contract=true, require_current=true)` for an architecture gate.
- **Snapshot-aware MCP**. `source` returns code only when the current file's bytes match
  the loaded graph's verified manifest. Rebuild older graphs to enable code previews.
  `reload` installs graph and indexes together and detects changes at identical counts.
  Graph schema 0.13 is unchanged.
- **Devkit v8** records the final graph path in the post-commit rebuild recipe. Run
  `codemap devkit update` to install the updated hook.

### Research
- **MCP surface audit** (R1-C137…C146). Ten findings on codmap 0.0.47, including
  reproducible limit and reload discrepancies and gaps in strict architecture checks.
  [Evidence](gaps/mcp_surface_audit_2026-11-24.md) and
  [design and verification](docs/design/mcp_surface_contract.md).
- **An independent call-graph accuracy benchmark** (R1-C132). Five public projects codemap was never tuned on
  (more-itertools, click, rich, markdown-it-py, jinja) are measured against the calls their own test suites
  make at runtime, with pre-registered predictions and controls. In 105 contradicted edges read by hand, one is
  a false edge. Deep explicit recall is 60–89%. Most misses on both sides are virtual dispatch: a call resolved
  to the declaring class's method entered an override. Results:
  [`research/bench/r1c132/RESULTS.md`](research/bench/r1c132/RESULTS.md) and
  [`docs/accuracy.md`](docs/accuracy.md#an-independent-benchmark-five-projects-against-their-own-tests).

## [0.0.47] - 2026-11-23

**A security release: fixes for the follow-up audit of 0.0.46** (FU-01…FU-03, R1-C133…C135). Schema 0.13;
**`ANSWER_FORMAT` 12 unchanged**; devkit **v7** (templates unchanged) — run `codemap devkit update`. The audit and the response:
[`docs/audits/2026-11-23-followup-response.md`](docs/audits/2026-11-23-followup-response.md).

### Security
- **devkit: a pin reached through a link the repository carries is refused** (R1-C133, follow-up audit FU-01; a
  bypass of the 0.0.46 fix for GHSA-c3hp-596c-2p77; advisory [GHSA-mjvh-v399-r45r](https://github.com/kogriv/codemap/security/advisories/GHSA-mjvh-v399-r45r)). 0.0.46 asked git whether the pin was a file of the
  repository only after following links, so a committed link `tools/codemap → /bin/sh` named in `.mcp.json`
  passed, and `devkit update` wrote it into the post-commit hook (reproduced: a commit ran a committed script).
  Now git is asked about the path as written and every directory on it, a console script is accepted by its
  content (it starts `codemap.cli`) rather than its name, and outside a git repository a pin inside the root is
  refused. A wrapper script named `codemap` is no longer kept as the pin (the devkit names it in a note and uses
  `python -I -m codemap`). Run `codemap devkit update`: it checks the pin again and rewrites the hook.
- **`refresh` reads the recorded recipe as `build` will** (R1-C134, FU-02). The check took the first `-o`,
  argparse the last; an abbreviated `--ou`, an attached `-oX`, and a recorded working directory that does not
  exist also slipped by, and the graph was written elsewhere. The recipe is now parsed by the same parser and
  its effective output compared from the directory the build will run in.

### Fixed
- **advise cache: two `--refresh` at once no longer lose the cache** (R1-C135, FU-03). Each publisher removed
  every generation but its own, so `current` could name a removed one and the packaged catalog was served
  without a word. A generation is now removed only when `current` does not name it and it is older than ten
  minutes; a split read is retried; a dangling pointer is reported in the notes.
- **devkit no longer promises a hook that is off**: with `hook: false`, `devkit status` (graph absent) and the
  `init` note said the post-commit hook would keep or deepen the graph; they now say to refresh it by hand.
  Reported by a consumer.

## [0.0.46] - 2026-11-23

**A security release, and the external audit's other findings** (R1-C121…C129). The audit and the response to it,
finding by finding: [`docs/audits/`](docs/audits/2026-11-23-external-response.md). Schema 0.13; **`ANSWER_FORMAT`
12 unchanged** (refusals and error texts change, no field is added); the `scope_id` value formula changes
(R1-C126); **devkit v7** — run `codemap devkit update`.

### Security
- **devkit no longer runs or writes what project files say** (R1-C121, external audit F-01/F-02/F-09;
  [gap note](gaps/devkit_trusts_project_files_2026-11-23.md); advisory
  [GHSA-c3hp-596c-2p77](https://github.com/kogriv/codemap/security/advisories/GHSA-c3hp-596c-2p77), 0.0.39–0.0.45). `devkit status` and `update` ran the codemap command
  found in `.mcp.json` (`--version`, and an interpreter from its shebang), and `update` wrote it into the
  post-commit hook, where it ran on every commit. Paths in `.codemap-devkit.json` (`agents_file`, `graph`,
  `package`, roots) were not checked, so `../x` wrote outside the repository, and `package`/`graph` reached the
  hook and CI unquoted. Now: only a pin of the shape the devkit writes, existing and not a file of the repository,
  is run or kept; paths must be relative, inside the repository after symbolic links, from `[A-Za-z0-9._/@+-]`,
  or the state is refused with exit 2 before any write; shell/YAML values are quoted; the python fallback pin is
  `python -I -m codemap`. **devkit v7** — run `codemap devkit update`.

### Added
- **`check --require-current`** (R1-C127, audit F-13): fails (exit 2) unless the graph is checked current. An
  unknown currency (a graph handed over without provenance, roots not found) passes by default — the R1-C70
  decision stands — and a strict gate can now refuse it. Excludes `--allow-stale`. A graph from `--build` passes.
- **CI supply chain** (R1-C128, audit F-15): GitHub Actions pinned by commit SHA (the same commits `@v4`/`@v5`
  pointed to), in codemap's CI and in the workflow the devkit generates; the SCIP archive is checked against its
  sha256 (equal to the digest GitHub publishes) before it is unpacked; a new `audit` job runs `pip-audit` over
  what `codmap[mcp,scip]` installs. No upper bounds on the package's dependencies — a library's choice.

### Documentation
- **The `pack` budget is an estimate, and the docs say so** (R1-C129, audit F-16): ~4 characters per token, not a
  model tokenizer; "never exceeds the budget" holds for codemap's count only; leave headroom (docs/pack.md, the MCP
  `pack` docstring). The answer shape is unchanged.
- **Dispatch by name is an over-approximation** (docs/dead-code.md): the module-wide pairing of `import_module`
  and `getattr` traces no data flow.

### Fixed
- **`serve` survives any JSON value, and a reload no longer interleaves with a request** (R1-C122, audit F-04,
  F-05). A line `null` (or `[]`, `42`, a string, `{"op": []}`) raised out of `Session.handle` and ended the
  process; now each gets a structured error and the next request is answered. `handle` holds a session lock for
  the whole request: the `--watch` thread's reload and a threaded MCP transport used to share the per-request
  fields (`resolved`, `limit`, `filter`, `scope`) and could swap `graph`/`query` mid-request.
- **A known cycle group counts as absorbed only when a larger cycle holds all of it** (R1-C123, audit F-08). 0.0.44
  took any overlap of two modules: `{a,b,c}` known and `{a,b,d}` now kept `{a,b,c}` listed and called it
  absorbed, so a later `a↔c` would have passed unseen. It is now stale and `ratchet --tighten` removes it; the
  ratchet adds `{a,b,d}`, so the `a↔b` part stays covered.
- **Graphs, their sidecars, the devkit state and the advise cache are published atomically** (R1-C124, audit F-10,
  F-11). `build -o` wrote the graph in place, so an interrupted write left a torn file and the `--watch` reload
  could read half of one. Writes now go to a temporary file in the same directory, fsync, `os.replace`. The advise
  cache publishes matrix + feed as one generation directory behind an atomically replaced `current` pointer, so a
  failure between the two files keeps the previous pair; a pre-0.0.46 top-level pair is still read and replaced.
- **A graph file and its sidecar are checked before codemap acts on them** (R1-C125, audit F-03, F-06, F-14).
  `Graph.from_dict` refuses a document whose structure is not a graph's (field types, unknown fields, a `file`
  that is absolute or climbs with `..`), naming the field; edge types and node kinds outside this build's
  vocabulary still load (a newer graph degrades, R1-C37). `source` reads only below the source root, symbolic
  links followed; `export vault` writes nothing if a note would land outside its directory; `refresh` repeats a
  recorded recipe only if it is a `build` writing back to the same graph.
- **The input identity includes each file's role** (R1-C126, audit F-07): `scope_id` is now `sha256r:` over
  path, role and content — the same files read as the package or as a consumer are different inputs. A graph
  recorded with the old role-blind `sha256:` id is compared by that formula and is not called behind for the
  change; an incremental build or a `watch` start from such a graph rebuilds fully once.

## [0.0.45] - 2026-11-23

Schema 0.13, **`ANSWER_FORMAT` 12** and devkit v5 unchanged.

### Fixed
- **Dispatch by name across functions** (R1-C120/f1): the `import_module("pkg.sub." + x)` and the
  `getattr(module, "run")` that make a dispatch are now paired within a module, not a function. The common runner
  — a factory returning the module, readers elsewhere — claimed nothing in 0.0.44. On the consumer's code the
  **high** rows of "Uncalled public" went from 21 to the 5 that are really dead.

## [0.0.44] - 2026-11-23

Schema 0.13 and **`ANSWER_FORMAT` 12 unchanged**; one new route value (`references:dispatch`). devkit v5 unchanged.

### Fixed
- **Plugins loaded by name are reached** (R1-C120): a scope with `import_module(f"pkg.sub.{name}")` (or
  `"pkg.sub." + name`) and `getattr(module, "run")` now references every `pkg.sub.<mod>.run` (new route
  `references:dispatch`, heuristic). Such functions left the "Uncalled public" list, where a consumer had 17 of
  21 **high** rows of this shape, and "Called only from outside the package".
- **A known cycle absorbed into a larger one is not stale** (R1-C120): `check` says it is absorbed and keeps it;
  `ratchet --tighten` no longer removes it. Before, following the advice and reverting the change would have made
  the old cycle "new".
- **The Russian rules block names other languages in Russian** (R1-C120).

## [0.0.43] - 2026-11-23

**Consumer findings, fixed.** Schema **0.13** unchanged; **`ANSWER_FORMAT` 12**: `report dead-code` (JSON) gains
`called_only_from_outside` and `uncalled_public`, `check` (JSON) gains `known_stale` when a known-cycles list is
declared, and a bound method handed on as a value is a new `references` route (`self`). **devkit v5** — run
`codemap devkit update`.

### Added
- **A ratchet for import cycles** (R1-C116): `known_lazy_cycles` and `known_type_only_cycles` in `[architecture]`
  list today's cycles by their modules. A declared list turns its gate on; a cycle inside a listed group passes,
  a new one or a known one that grew fails `check` (and says which group it grew from), a group with no cycle left
  is a note. `codemap devkit ratchet --cycles` writes the region; later `ratchet` runs keep it current and
  `--tighten` removes groups that hold no cycle. **devkit v5**: run `codemap devkit update`. Asked for by a consumer
  whose contract recorded two lazy cycles in a comment while the tree had four.

- **The agent rules block in Russian, and in a file of your choice later** (R1-C115): `devkit init|update
  --agents-lang ru` writes the block in Russian with the same commands (the template guard counts both);
  `devkit update --agents-file F` moves the block, removing an untouched old one and keeping an edited one with a
  note. A repeated `init` used to ignore `--agents-file` silently; it now does what `update` does with it.

### Fixed
- **dead-code saw a callback as dead and a test call as nothing** (R1-C118). A bound method handed on as a value
  (`bus.on("x", self._handler)`, `prepare=self._migrate`) had no edge and was graded **high**; it is now a
  `references` edge (resolution `self`, a new route) and grades **low**. In a consumer root, a module bound by
  `from pkg import w` was not an alias, so `w._f()` in a test made no edge. New in the report: **Called only from
  outside the package** (every use from tests/scripts), and a line counting the public module-level functions with
  no inbound edge — `report dead-code --public` lists them (`uncalled_public`, `called_only_from_outside` in JSON).
  On the dogfood graph the private candidate list is unchanged.
- **The first build in a fresh clone** (R1-C119): `build -o` creates the output directory before the parse instead
  of failing after it; `--graph` naming a missing file is refused before any work with the command that makes one;
  `refresh` no longer prints a literal `{graph}`; `devkit status` with no graph gives the exact first build.
- **devkit writes the contract only from a graph this codemap built over the current tree** (R1-C114). `init` used
  any `.codemap/graph.json` it found, with or without `--no-build`, and `devkit ratchet` did the same: a graph from
  another codemap version, or one behind its tree, gave an `allowed` list the gate would not agree with on its
  first run. Both now refuse such a graph and say why (`init` with a note, `ratchet` with exit 2). The `--no-build`
  help no longer claims the contract is then not written. Reported by a consumer project after `init --ratchet
  --no-build`.
- **devkit init leaves a graph that `check` accepts right away** (R1-C117). The graph was built before the rules
  file was written; with the rules file inside a `--docs` root the first `check` exited 2, "behind — 1 added". Now
  the artifacts are written first and the graph after them; a graph that is behind or from another codemap is
  rebuilt when building is allowed (`--no-build` still refuses it, R1-C114).
- **devkit init and update say when the pin cannot serve MCP** (R1-C117): written MCP entries for an interpreter
  without the `mcp` extra were reported only by `status`; now `init`/`update` name it and exit 1.
- **`--codex` from a linked git worktree is named** (R1-C117): `.codex/config.toml` records `cwd`, and from a
  `git worktree add` checkout that path is usually temporary; the note says to run `devkit update` in the main
  checkout after the merge.

## [0.0.42] - 2026-11-21

**`advise` has a recipe for Rust.** Schema **0.13**, **`ANSWER_FORMAT` stays 11**: the `advise` answer gains an
additive key `recipe`; every other answer is unchanged.

- **The recipe** (R1-C111, R1-C112). `codemap advise --lang rust` (or `--root` on a Rust tree, or MCP
  `advise(languages=["rust"])`) starts with one row per audit axis: navigation, dead code, module cycles, layers,
  change impact, duplication, security and dependencies, API semver, lint, unused dependencies. Each row names
  what to use, what a lab tool adds, and what to avoid, with the evidence. Measured on ripgrep 15.2.0 against
  rust-analyzer and cargo-modules, with a planted copy for the audit axes: `research/tools/_rust/README.md`.
- **New catalog entries.** Eight Rust needs (`rs-dead-code`, `rs-module-cycles`, `rs-layers`, `rs-impact`,
  `rs-security-deps`, `rs-api-semver`, `rs-lint`, `rs-unused-deps`); nine native tools (rustc, Clippy,
  rust-analyzer, cargo-modules, cargo-audit, cargo-deny, cargo-semver-checks, cargo-machete, cargo-udeps);
  Rust measurements for CodeGraph, GitNexus, roam-code (new card), OntoIndex, graphlens and jscpd. Catalog:
  29 needs, 62 tools, 138 claims (42 measured).
- **A language named in the question filters like `--lang`.** "ts call graph" no longer shows a tool measured
  on Rust as measured; a measurement on a language other than Python says which, even without a filter.
- **Guards.** A recipe naming an unknown tool, need or language, a number without evidence, recipe evidence
  that does not resolve, and a claim with evidence from the Rust benchmark but no `measured_on = ["rust"]` are
  catalog problems (eight code mutations, each red). Python answers are tested equal to those of the same
  catalog with every Rust addition removed.
- The E1 guard lets a tool without a card hold a claim past `read` only with its own evidence.

## [0.0.41] - 2026-11-21

**`advise` respects the language it is asked about.** Schema **0.13**, **`ANSWER_FORMAT` stays 11**: the `advise`
answer gains additive keys (`excluded`, `language_filter`, `measured_on`, `status_note`), and every other answer is
unchanged.

- **Fixed:** with a language filter, `advise` filtered needs but not tools. Asked about Rust, it offered radon
  (Python only) for complexity and fallow (TS/JS only) for duplicates. Now a tool whose recorded languages do not
  include the asked language is left out and listed under `excluded`.
- **Fixed:** a measurement made on Python was shown as `measured` for any language. Asked about another language,
  such a claim now shows as `read`, with "measured on python only".
- Tool `languages` is now a closed vocabulary: real language names, or `any` for language-agnostic tools.
  Free text moved to `languages_note`. A guard enforces it.

## [0.0.40] - 2026-11-21

**`advise`: the codemap lab's verified knowledge of other tools, served to the agent.** Schema unchanged
(**0.13**). **`ANSWER_FORMAT` becomes 11:** a not-found resolution whose input names a source file codemap
does not read (`web/app.ts`, `cmd/main.go::Run`) carries `outside_graph: {language, advise}`, and there is a new
op `advise`. Every other answer is unchanged; the `check` markdown differs only in the format line. **The devkit
moves to v3: run `codemap devkit update`.**

- **New: MCP tool `advise` and `codemap advise`** (R1-C110, design [`docs/design/advise.md`](docs/design/advise.md),
  guide [`docs/advise.md`](docs/advise.md)). For a need such as "ts call graph", duplicates, security patterns or
  DB query counts it gives:
  - codemap's own coverage, with the tests in its suite that prove it;
  - the other tools, each claim marked `measured`, `probed`, `read` (nobody in the lab ran it) or `rejected`,
    with version, date and a link to the evidence;
  - `stale` and `drift` when a claim may be out of date.

  `--root` detects a repository's languages and shows what codemap does not cover there. The catalog has 21
  needs and 51 tools. Its 108 claims are 23 measured, 18 probed, 58 read and 9 rejected.
- **New: `codemap advise --refresh`.** The catalog (`matrix.toml` plus `feed.json` with the latest releases and
  news) is fetched from `main` into the user cache. A copy is accepted only when it parses, passes the schema
  and is newer; any failure keeps the packaged copy and says why. No codemap release is needed for new
  knowledge to reach agents.
- **New: the generated inventory [`research/matrix.md`](research/matrix.md).** It shows what codemap covers,
  what the lab measured and what it has only read. A test compares it with its render.
- **Guards:**
  - every evidence link resolves to a heading in a research card;
  - every status meets its requirements;
  - every test codemap cites exists;
  - every card has a tool;
  - the README counts match the catalog.
- **The boundary in answers.** The MCP instructions send questions outside the Python graph to `advise`. The
  devkit rules block (v3) says the same and names the languages found outside Python.
- **Lab flow:** `research/tools/_watch/releases.py` reads PyPI, npm and GitHub for 48 watched tools and lists
  the claims whose tool has moved past the measured version. A weekly routine scouts for new tools and
  advisories and proposes them on a branch for review.

## [0.0.39] - 2026-11-21

**`codemap devkit`: a repository adopts codemap in one command, and the adoption stays current.** Schema
unchanged (**0.13**). **`ANSWER_FORMAT` stays 10:** a contract without the new key is judged and rendered
exactly as before; JSON gains one additive key; the refusal of an invalid contract lists `allowed` among the
known keys (wording).

- **New: `codemap devkit init | update | status | ratchet | brief | touched | index | usage`** (R1-C108, design
  [`docs/design/devkit.md`](docs/design/devkit.md), guide [`docs/devkit.md`](docs/devkit.md)).
  - What `init` writes: the agent rules block in `AGENTS.md`, which Claude Code and Codex both read; the MCP
    server for Claude Code (`.mcp.json`) and, opt-in, Codex; a post-commit graph rebuild; a starter
    architecture contract written from the graph; opt-in Claude Code hooks; an opt-in CI gate.
  - It writes only regions it owns. The hash of each is recorded in `.codemap-devkit.json`, so a region
    edited by hand is kept and reported, and an artifact the devkit did not write is never overwritten
    without `--force`. The pin stays the project's.
  - Measured on a 196k-line project: `init` takes 1 min 13 s with the graph, and `status` and `check` are
    green straight after.
- **New: the `allowed` ratchet in `[architecture]`.** Every import between two layers must be a listed pair,
  at every import scope. A pair nothing uses any more is a note, never a violation.
  - `codemap devkit ratchet` writes the list from a graph, and `--tighten` removes unused pairs while keeping
    hand lines.
  - Measured on 53 tangled layers: 624 pairs, and a test import was named exactly.
  - A contract with `allowed` needs codmap ≥ 0.0.39.
- **What keeps the devkit current is the suite.** Every command in every template parses with the CLI
  parser, every MCP tool named exists, and templates cannot change without `DEVKIT_VERSION` (now 2), also
  checked over git history.
- **New: `codemap devkit usage`** counts `mcp__codemap__*` calls against grep in local Claude Code
  transcripts, so "is the tool used?" has a number.
- **Fixed: modules of a namespace subpackage had no source** (R1-C109, design
  [`docs/design/namespace_source.md`](docs/design/namespace_source.md)). Their function-local, class-body,
  `TYPE_CHECKING` and dotted imports were silently lost, and a module file whose name is not an identifier
  (`0001_initial.py`) was dropped as `unread`. Both have been wrong since 0.0.38 (R1-C94).
  - On a Django project with three apps without `__init__.py`: 16 layer pairs and 18 `unread` migrations
    recovered.
  - On the R1-C94 corpus: two of 12 repositories gain function-local imports, and the other ten graphs are
    identical.
  - Closes R1-C105, whose hypothesis (a name clash with coverage.py) was wrong.
- `python -m codemap` works (the devkit pins it when there is no console script).

## [0.0.38] - 2026-11-10

**A repository root builds with its modules and its import edges.** Schema unchanged (**0.13**).
**`ANSWER_FORMAT` stays 10:** no layout or field meaning changes. Graphs change only where modules were dropped
or flat import edges pointed at the wrong module; bquant's and bquearch's graphs are identical to 0.0.37.

- **Fixed: a directory without `__init__.py` inside a package was dropped** (R1-C94 D1, design
  [`docs/design/root_builds.md`](docs/design/root_builds.md)). griffe skips it on purpose; Python imports it as a
  namespace subpackage. codemap now reads it statically (griffe's `visit`, no import). On 12 RepoBench repositories
  built from the root: `unread` files 59 → 0, modules 632 → 707.
- **Fixed: a dotted flat import pointed at the head** (R1-C94 D2). `from engine.dataset import get` gave
  `imports … → engine`; it is now `→ engine.dataset`, and `from common import config` is `→ common.config`.
- **New: on a namespace root, imports anchored at the root resolve** (R1-C94 D3). A module in a subdirectory
  importing a package at the repository root (`from python.net import f`) gets its `imports` edge and its calls,
  labelled `resolution="flat"`. A sibling with the same name wins; a regular package is never root-anchored.
  Exact import edges on the 12 repositories: 28 → 694.
- Correction recorded in `research/repobench_context.md`: R1-C93's "codemap cannot build such a repository at all"
  was never measured; the harness, not codemap, required a regular package.

## [0.0.37] - 2026-11-10

**`build` never imports the target, and degrades instead of crashing on foreign trees.** Schema unchanged
(**0.13**). **`ANSWER_FORMAT` stays 10:** a tree without compiled modules and without the alias shape below
builds byte for byte as before.

- **Security: `build` executed compiled modules of the tree it analysed** (R1-C96, design
  [`docs/design/build_on_foreign_trees.md`](docs/design/build_on_foreign_trees.md); found while analysing
  R1-C93's build failures). The README promises codemap never imports the target, but `griffe.load` ran
  with griffe's default `allow_inspection=True`. A module griffe cannot read from source (a `.so`/`.pyd`
  extension, or a sourceless `.pyc` beside the package) was imported, which runs its code. A marker probe
  confirmed it on 0.0.10, 0.0.20 and 0.0.36 under Python 3.12, fast tier and `--deep`. **Anyone who ran
  `build`, `serve --watch`, `refresh` or a build hook on an untrusted tree on 0.0.36 or earlier ran any such
  file in it.** Inspection is now off. Compiled modules without source are listed in
  `provenance.inputs.compiled`, with the note `compiled_modules_not_loaded`.
- **Fixed: a base class re-exported from an absent package crashed the build** (R1-C95 D3). `class
  Mine(PathHandler)`, with `PathHandler` imported from the package's own module that re-exports it from an
  uninstalled third-party package (detectron2's `utils/file_io.py` does this), raised `Could not resolve
  alias`. The base is now skipped: `self.<inherited>()` stays unresolved, the rest of the class resolves.
- **Fixed: a compiled copy beside its source crashed the build** (R1-C95). With `md.py` and
  `md.cp38-win32.pyd` side by side, griffe could pick the `.pyd` (directory order), and the behavior layer read
  it as UTF-8. The module is now built from `md.py` on any filesystem, and no layer reads a non-`.py` file as
  source.
- The facade refusal (R1-C57) now also names the other cause: a module imported through `sys.path` (a script
  layout, R1-C94).

## [0.0.36] - 2026-11-09

**A graph and its sidecar must describe one build.** Schema unchanged (**0.13**). **`ANSWER_FORMAT` stays 10:** a
matched pair behaves exactly as before.

- **Fixed: an incremental build next to a foreign sidecar lost edits** (R1-C92, design
  [`docs/design/sidecar_pair.md`](docs/design/sidecar_pair.md); asked by bquearch). The incremental baseline is
  `graph.json.meta.json`, not the graph. A graph replaced from outside with the old sidecar left beside it
  diffed against another tree: a graph from state 0 next to a sidecar from state 1 missed every edit in between
  and still said `incremental`. A pair whose `scope_id`s differ is now a full build, with the reason given.
- **Every full build inside `--incremental` prints its reason**: `[incremental] full: 0 module(s) recomputed
  (builder-changed)`. This covers a different codemap version, tier or sample count, and a mismatched sidecar.
  The reasons were computed and never shown; bquant saw a 153 s "incremental" build after a version change with
  no word why.
- **`currency` ignores a foreign sidecar** (R1-C92 D2) and checks from the graph's provenance roots, so a
  replaced graph gets neither another build's recipe nor its counts.
- `docs/incremental.md`: whoever replaces a graph file moves its sidecar with it.

## [0.0.35] - 2026-11-09

**Every route the extractor emits is graded, and a graph from a newer codemap says so.** Schema unchanged
(**0.13**). **`ANSWER_FORMAT` stays 10:** no answer changes layout or field meaning.

- **Fixed: consumer-helper edges were graded `unknown` since 0.0.28** (R1-C91, design
  [`docs/design/route_vocabulary_drift.md`](docs/design/route_vocabulary_drift.md); reported by bquant).
  R1-C80's route `local` (a test calling, or naming, a helper defined in its own module) never got a row in
  `RESOLUTIONS`. On bquant that was 1107 edges per repo graph. `stats` counted them as `unknown`, and
  `callers` / `callees` / `impact` with `min_confidence` dropped them. They are now `exact`, the consumer form
  of `module`. Graphs built by 0.0.28–0.0.34 are graded correctly without a rebuild. `tests` was not affected.
- **The builders check the route table** (R1-C91 D2). `extract`, `extract_repo` and `update_graph` refuse a
  graph carrying a route the table does not know. Every build in the suite now guards the table, not a fixture
  list someone has to remember to extend.
- **`graph_from_newer_tool` diagnostic** (R1-C91 D3, D4). A graph built by a newer codemap than the one reading
  it loads silently, because the schema is the same, and its unknown routes read as `unknown`. The new
  warning names both versions and counts the unknown routes. It appears in `stats`, report headers, `build`
  and the API / audit reports, and a cold `--graph` read prints it once on stderr. A server already running old
  code cannot show it; restart it.

## [0.0.34] - 2026-11-06

**Incremental builds for repo-scoped graphs, three incremental defects fixed, and a graph built elsewhere is
checked.** Schema unchanged (**0.13**). **`ANSWER_FORMAT` 9 → 10.**

- **`build --incremental` works for repo-scoped graphs** (R1-C86, design
  [`docs/design/incremental_repo_scope.md`](docs/design/incremental_repo_scope.md)). With `--consumer`/`--docs`,
  the core is now updated incrementally, and the consumer and doc scans (~6 s on bquant) rerun in full. On the
  fast tier the result equals a full build for core, consumer and doc edits, added and removed modules. `watch`
  with consumers, which is how both neighbours run their MCP loops, takes the same path.
- **Fixed: an incremental build of a package below the git root saw no edit** (R1-C86 D0). In a git tree, scope
  paths are relative to the repository root, so `research/shared/m.py` never matched the package `shared`. The
  build said `unchanged`, kept the old graph, and `watch` kept serving it.
- **Fixed: a removed module's internal calls survived an incremental build** (R1-C86). By longest prefix, they
  belonged to the package's unaffected root module and were spliced forward.
- **Fixed: an incremental build dropped `calls_nested` / `calls_shadowed` from every unaffected module**
  (R1-C86, found by replaying bquant's history). The splice list missed two keys the same pass stamps. A guard
  now derives the list from the passes.
- **Deep incremental: spliced callers keep their Protocol fan-out** (R1-C86 D2). The fan-out now runs again after
  the splice.
- **A graph built elsewhere is checked from its own roots** (R1-C90, design
  [`docs/design/currency_without_recipe.md`](docs/design/currency_without_recipe.md)). Without a usable recipe,
  `currency` resolves the graph's `provenance.roots` under the current directory (or `--source-root`) and
  reports `current`/`behind` with `via`. A cold CLI read that still cannot check prints one `[note]`.
- **`ANSWER_FORMAT` 9 → 10** (`currency.via`). Schema unchanged.

## [0.0.33] - 2026-11-06

**Every served answer says which tree it is about; `review` names changed doc pages.** Schema unchanged
(**0.13**). **`ANSWER_FORMAT` 8 → 9.**

- **Every served answer says whether its graph matches the tree** (R1-C85, design
  [`docs/design/mcp_graph_currency.md`](docs/design/mcp_graph_currency.md)). bquant's MCP server answered for a
  month and a half from a graph 118 commits old, and no answer said so. Changes:
  - every serve/MCP envelope carries `currency`: the R1-C70 check of the **served** graph against the source tree
    now, `current`, `behind` (with counts and a hint) or `unknown` (with a reason);
  - the check is cached for `--currency-ttl` seconds (default 10, measured 40–110 ms per check), its age is
    stated, and `reload` drops the cache;
  - `stats` shows it beside `freshness`;
  - a cold CLI read of a graph that is behind warns once on stderr.
- **`review` names the doc pages a diff changes** (R1-C89, design [`docs/design/review_docs.md`](docs/design/review_docs.md)).
  On bquant, a diff of `docs/api/analysis/*.md` against a graph built with `--docs docs` gave "0 changed
  symbol(s)" and "Unresolved hunks: 3". The pages are graph nodes without lines. Now `changed_docs` lists each
  page with the symbols it documents, and the markdown says to check that the pages still describe the code.
  Doc pages stay out of the risk ranking.
- **`ANSWER_FORMAT` 8 → 9** (the envelope gains `currency`; review gains `changed_docs`). Schema unchanged.

## [0.0.32] - 2026-11-06

**`review` finds a diff's files when the graph was built from a subdirectory; methods outside a Protocol are
reached.** Schema unchanged (**0.13**). **`ANSWER_FORMAT` 7 → 8.**

- **`review` places a diff's paths when the graph was built from a subdirectory** (R1-C87, design
  [`docs/design/review_path_base.md`](docs/design/review_path_base.md)). A plain `git diff` is relative to the git
  root. bquearch builds from `research/`, so nothing matched, and the answer was "0 changed symbol(s)", which
  reads as "nothing touched". Now:
  - a path is placed by a unique suffix in either direction, and the mapping is shown;
  - an ambiguous path is named with its candidates;
  - a Python file that cannot be placed is listed in bold, apart from unresolved lines;
  - a diff where no Python file is in the graph exits 2.
- **A method outside a Protocol, on a Protocol-typed receiver, reaches the implementers that have it**
  (R1-C88, design [`docs/design/protocol_outside_method.md`](docs/design/protocol_outside_method.md)). bquearch
  calls `fc.member_values(…)` on a `PathForecaster` after `hasattr`, and only some models define it. In tests,
  this is now a `protocol` fan-out to those models, `low` in `tests`. A concrete class is not guessed.
- **`ANSWER_FORMAT` 7 → 8** (review summary fields). Schema unchanged.

## [0.0.31] - 2026-11-06

**Methods behind a Protocol are reachable, and `tests` says when it guessed.** Schema unchanged (**0.13**).
**`ANSWER_FORMAT` 6 → 7.**

- **Methods behind `build() -> Protocol` are reachable** (R1-C81, design
  [`docs/design/protocol_dispatch.md`](docs/design/protocol_dispatch.md)). On bquearch, `tests` answered `unknown`
  for every model method behind the `PathForecaster` Protocol, which is built by a factory through a registry
  alias. Four changes:
  - Protocol implementers are linked **by structure**: every method, with the same parameter names and kinds.
    A name-only match was measured and rejected, because it put four swing strategies under a two-method shape
    Protocol on bquant. With parameters, it reproduced bquant's registry links and added one class that does
    implement the Protocol.
  - A call on a Protocol method **fans out** to each implementer (`resolution: "protocol"`, heuristic).
  - In a test, a call on a receiver typed by a constructor or a **return annotation** is an edge
    (`resolution: "typed"`). `Engine().run()`, the known limit of `tests` since R1-C24, is now one hop away.
  - `tests` **row confidence is route-aware**: a test reached only through a dispatch guess (registry or
    Protocol) is `low`, with a caveat.
- **`ANSWER_FORMAT` 6 → 7** (tests confidence). Schema unchanged: no new edge type, two new resolution values.

## [0.0.30] - 2026-11-06

**`review` names what changed, and a module constant has readers.** Schema unchanged (**0.13**).
**`ANSWER_FORMAT` 5 → 6.**

- **`review` reads the changed lines, not the hunk** (R1-C82, design
  [`docs/design/review_changed_lines.md`](docs/design/review_changed_lines.md)). On bquearch, a one-line edit of
  the tuple constant `SURFACE_NAMES` came back as `[high] shared.contracts` with "123 site(s) — check on signature
  change", plus an untouched neighbour constant. The constant itself was `[low]` with no consumers. Three causes,
  three fixes:
  - the diff's context lines no longer count as changes;
  - a blank or comment line between definitions names nothing;
  - a module's dossier counts direct references to the module (its importers), not every member's callers, and
    has no call-site contract.
- **Module constants have readers.** A bare-name read of a module attribute inside a function
  (`from pkg.contracts import NAMES` … `x in NAMES`, or in the same module) is now an `accesses` edge with
  `resolution: "name"`; locals shadow. So is a read at module level or in a class body, with the module or class
  as the source: bquearch's import-time check `if set(SURFACES) != set(SURFACE_NAMES): raise` is a reader. `impact` and `review` see who reads a constant. A constant's
  risk counts its readers.
- **`ANSWER_FORMAT` 5 → 6**: the review dossier of a module changed meaning. No new edge type, only a new
  resolution value `name`, declared in the resolution table. `check` changes by its trailer alone.

## [0.0.29] - 2026-11-05

**Repo-scope roots are checked, and a graph built elsewhere prints a `pytest` line that runs.** Schema unchanged
(**0.13**), `ANSWER_FORMAT` unchanged (**5**): no answer changed shape. New refusals exit 2 on input that used to
pass silently.

- **A `--consumer` / `--docs` root that is not a directory is refused** (R1-C84, design
  [`docs/design/missing_roots.md`](docs/design/missing_roots.md)). `build`, `scope` and `watch` accepted a
  missing path, a file, or two roots in one string (`--consumer tests,examples`) with exit 0. The scanner
  skipped the root, and the provenance listed it as read. On bquant that left a repo graph with no tests. They
  now exit 2 before the core is extracted, name every bad root, and leave `-o` untouched. `extract_repo` raises
  `ValueError` on the same problems. A comma-joined pair of existing roots gets the split command as a hint.
  `refresh` of a graph whose root was deleted since is refused the same way. `watch` reports a refused rebuild
  as failed instead of "rebuilt". Valid builds are unchanged.
- **`tests --source-root DIR`, and a graph built elsewhere finds its paths from the current directory**
  (R1-C83, design [`docs/design/foreign_graph_paths.md`](docs/design/foreign_graph_paths.md)). The `pytest`
  line was resolved only against the build directory recorded in the sidecar. For a graph built on another
  machine (bquant builds post-commit elsewhere), a correct line run from the repo root drew "1 of 1 path(s)
  could not be located", and from anywhere else there was no way to name the root. The CLI now tries the
  current directory after the recorded one, rewriting only paths it found. `--source-root` makes one directory
  the only base. `report --source-root` finally reaches the dead-code whitelist: the code already read it, but
  the flag did not exist. JSON answers are unchanged.

## [0.0.28] - 2026-11-05

**`tests` finds the tests behind a helper and says when there are more.** Schema unchanged (**0.13**,
seventeenth release running). **`ANSWER_FORMAT` 4 → 5:** the `tests` answer changed shape (a `next_band` field,
a "… N more test(s) at distance d" line, new caveat wording, `--all-bands`), and its distances move where a test
helper sits on the path. Repo-scoped graphs (`--mode full`) gain edges inside consumer roots; core edges, the
node set and `check` output are unchanged.

- **A test calling a helper in its own module is an edge** (R1-C80, design
  [`docs/design/tests_through_helpers.md`](docs/design/tests_through_helpers.md)). Consumer roots had edges
  into core only, so a test reaching a symbol through `_vector` or `_run` beside it was unreachable at any
  depth. On bquant, `tests trades_at_exit` returned one test where coverage.py shows eight; the six behind
  `_vector` are now found. Edges carry `resolution: "local"`.
- **The answer names the next band**, and `--all-bands` (MCP `all_bands`) lists every band within `--depth`,
  each test with its distance and confidence. The caveat says the nearest band closed the answer, not
  "searched N hop(s) back".
- **A helper still costs a hop, as measured.** Making a module-level test helper free was tried and measured
  against coverage.py on bquant and codemap: 72–80% of the tests it pulled into the nearest band are not
  executed by them. It shipped narrowed: only a function nested in a test is free (it is the test's own body).
  Median precision of the answer stays 1.00 on both suites; hit rate rises slightly.
- **The `tests` answer is pinned** (`TESTS_SHA`): its shape could move unnoticed before, because none of the six
  pinned surfaces was `tests`.

## [0.0.27] - 2026-11-05

**The gate can forbid a chain, and refuses a rule that contradicts itself.** Schema unchanged (**0.13**,
sixteenth release running). **`ANSWER_FORMAT` unchanged (4):** an existing contract gives byte-identical output
(checked on bquant and bquearch); the chain answer appears only for a contract that opts in, under the existing
`edges`/`modules` fields.

- **`forbidden` with `indirect = true` bans every chain of imports** (R1-C78, design
  [`docs/design/forbidden_chains.md`](docs/design/forbidden_chains.md)). A plain item judges one edge, so
  `data → core → analysis` passed `{ from = "data", to = "analysis" }`. With the flag, the gate walks the core
  import graph (every import scope, any module, undeclared layers included) and lists the edges where the chain
  enters `to`, each with a shortest chain from `from`. A green run says `forbidden (8, 3 indirect)`. On bquant
  with a planted `core → analysis` import, the broken items and chain lengths match grimp's on all four trees.
  The default stays direct.
- **A rule that names one layer twice is refused** (R1-C79, design
  [`docs/design/self_contradicting_rules.md`](docs/design/self_contradicting_rules.md)). A layer repeated in
  `layers` overwrote its own rank and inverted the stack: the gate named a legal edge and passed the upward one.
  A repeated member of an `independent` group, or `from == to` in `forbidden`, could never fire yet counted as
  applicable. All three are now schema problems, exit 2, the R1-C69 path.
- **The gate probe battery** (R1-C77, design [`docs/design/gate_probe_battery.md`](docs/design/gate_probe_battery.md)):
  36 probes in the suite (import shapes, contract shapes, graph currency), the questions first asked of
  import-linter. It found R1-C79.

## [0.0.26] - 2026-11-04

**A misspelled contract table no longer passes.** Schema unchanged (**0.13**, fifteenth release running).
**`ANSWER_FORMAT` unchanged (4):** the refusal is the existing error path; only which inputs reach it changed.

- **A misspelled `[architecture]` table is refused** (R1-C76, design
  [`docs/design/contract_table_typo.md`](docs/design/contract_table_typo.md)). `[architectur]`, `[Architecture]`
  and other near misses read as "no contract" and exited 0, unless `--require-contract` was passed. Now `check`
  exits 2 and names the table, also when a real `[architecture]` sits beside it. Found by asking codemap the
  question its import-linter card asked of import-linter. Other tables are not checked; no answer-format change.

## [0.0.25] - 2026-11-04

**A call through a re-exported class resolves.** Schema unchanged (**0.13**, fourteenth release running).
**`ANSWER_FORMAT` unchanged (4):** no output changed shape; graphs gain `calls` edges and counters move from
`unresolved` to `resolved`. One item, found by comparing with Graphify.

- **A call through a class name that came in by a package re-export resolves** (R1-C75, design
  [`docs/design/reexported_class_calls.md`](docs/design/reexported_class_calls.md)). `from pkg import Cls` +
  `Cls.method()` was unresolved in the fast tier, while `Cls()` through the same import, and the same call
  after a direct import of the defining module, resolved. bquant gains 6 call edges, pytest 8, exactly the
  independently predicted pairs. Found by comparing with Graphify. No schema or answer-format change.

## [0.0.24] - 2026-11-03

**Every call site is counted somewhere, and the CLI says which version it is.** Schema unchanged (**0.13**,
thirteenth release running). **`ANSWER_FORMAT` 3 → 4**: `report behavior` changed shape: its call-site
heading counts the whole package and a parts line names where the sites are. Nothing else changed shape;
`check` output on a valid contract changes by its trailer alone. In the graph, class bodies now make
`calls` edges (bquant: +16), and new counter keys appear in `extras`; `imports` is untouched.

- **Every call site is counted somewhere, and the counts add up to the source** (R1-C74, design
  [`docs/design/call_site_conservation.md`](docs/design/call_site_conservation.md)). **`ANSWER_FORMAT` 3 → 4.**
  - `report behavior` printed function bodies' resolution as if it were the package's. Module-level code,
    nested functions and class bodies were outside it, and class bodies were outside the call graph too.
  - Now every scope has a counter (modules, classes, `calls_nested` on the owner), class bodies make `calls`
    edges, and the report names the whole and its parts.
  - On bquant, codemap and pytest the counts equal every `ast.Call` in the source.
  - Found by that check: a node with two standing bodies (an `if`/`else` definition, a property setter) had
    its counter **overwritten** by the last body. And a def nested in a method, named like another method,
    **was taken for that method**: a false self-loop in pytest. Both fixed.

- **`codemap --version`** (R1-C73, design [`docs/design/cli_version.md`](docs/design/cli_version.md)). Prints
  `codemap 0.0.24 · answer format 4 · schema 0.13`, adding `@commit` (and `(dirty)`) from a source tree. It
  is built from the same identity every graph records as `provenance.tool`, so the CLI and the artifact
  cannot disagree. Before, the flag was an argparse error asking for a command.

## [0.0.23] - 2026-11-03

**The architecture gate stopped saying "ok" without checking, and the import graph stopped inventing and
losing edges on two ordinary spellings.** Schema unchanged (**0.13**, twelfth release running).
**`ANSWER_FORMAT` 2 → 3**: the gate's verdict changed shape. An invalid `[architecture]` section is
refused, and `check --graph` carries a currency line and a `graph_currency` block. `check --build` on a
valid contract changes by its trailer alone. Five items, all found by probing our own gate the way we had
probed grafema's (gap [`contract_silent_passes_2026-11-03`](gaps/contract_silent_passes_2026-11-03.md)).
Each was pre-registered before its code.

**Behaviour changes to act on:**
- `check --graph` on a graph behind its source tree **exits 2** (`--allow-stale` to keep the old exit).
- A contract with an unknown key or a mistyped value **exits 2** instead of passing.
- Graphs of packages that write `import a.b.c`, or that have a module named like a stdlib module, change
  edges (fewer false, more true).

- **The flat-layout inference stays out of a package whose twins are stdlib names** (R1-C72, design
  [`docs/design/flat_inference_in_packages.md`](docs/design/flat_inference_in_packages.md)).
  - A bare import is rewritten to a sibling module only with evidence that the directory itself is on
    `sys.path`: a bare sibling import that is not a stdlib name, or a namespace root.
  - pytest 9.1.1 loses exactly its 65 false `flat` edges (`import warnings` → `_pytest.warnings`,
    `_pytest.doctest → _pytest.doctest`). Calls and attribute reads through those names now count as
    external.
  - bquant and codemap graphs are byte-identical. Flat layouts, including the mixed one R1-C21 pinned,
    are unchanged.

- **The fast tier follows a call through an attribute chain rooted at an import** (R1-C71, design
  [`docs/design/attribute_chain_calls.md`](docs/design/attribute_chain_calls.md)).
  - `pkg.analysis.b.f()`, `pa.b.f()` and calls through re-exports now resolve, as `b.f()` always did.
  - A chain rooted at an external import counts as `external` at any depth, no longer as `unresolved`.
  - `import pkg; pkg.f()` is internal.
  - Measured on `_pytest` (pytest 9.1.1): exactly the 16 call pairs an independent AST script predicted.
  - bquant and codemap: no edge changes; only `extras.calls` counters move, from `unresolved`/`dynamic`
    to `external`.
  - Found while reconciling: the flat-layout rule rewrites stdlib imports (`import warnings`) to
    same-named package modules; 65 false edges in `_pytest` (R1-C72, open).

- **`check --graph` says whether the graph is the tree it judges** (R1-C70, design
  [`docs/design/check_graph_currency.md`](docs/design/check_graph_currency.md)).
  - The input scope is re-derived from the build recipe beside the graph and compared by `scope_id`.
  - A graph behind its source tree is named, with counts, and **exits 2**. `--allow-stale` keeps the
    verdict's exit code and the line.
  - "Not checked" is named with its reason; "current" is one line.
  - MCP `check` carries `graph_currency` and answers `ok: false` when the graph is behind.
  - Before, a graph built before a forbidden import answered "✅ Contract satisfied". `--build` output is
    unchanged.
  - **Behaviour change:** `check --graph` output gains a currency line, and a stale graph fails the gate.

- **A contract the gate cannot fully read is refused** (R1-C69, design
  [`docs/design/contract_validation.md`](docs/design/contract_validation.md)). `[architecture]` is
  validated against a closed schema: unknown keys (with the nearest known one suggested), flags that are
  not booleans, `layers` that is not a list of strings, `independent` groups of fewer than two,
  `forbidden` items without exactly `from`/`to`.
  - Any problem refuses the whole contract: `check` exits 2, MCP answers `ok: false`, and every problem
    is named.
  - Before, `forbiden = [...]` read as "no contract found" (exit 0). Beside `no_cycles = true` it read as
    "Rules enforced: no_cycles". `no_cycles = "false"` switched the rule on.
  - Valid contracts give byte-identical output (bquant, codemap). **Behaviour change:** a contract with a
    key from a newer codemap is refused by an older one.

- **`import a.b.c` depends on `a.b.c`, not on `a`** (R1-C68, design
  [`docs/design/dotted_imports.md`](docs/design/dotted_imports.md)). griffe files a dotted import
  under its bound name, so the `imports` edge went to the root package. A contract banning
  `core → analysis` answered "✅ satisfied" over `import pkg.analysis.b`. Under
  `if TYPE_CHECKING:` the same root left an **eager** edge to the head. Both fixed; a plain `import a`
  beside it keeps its edge. Schema unchanged.
  - Measured on `_pytest` (pytest 9.1.1): exactly the 6 new and 6 removed pairs an independent AST
    script predicted, plus one edge whose scope became `module`.
  - bquant and codemap graphs are byte-identical (fast tier). Build time +1.8 %.
  - Not fixed: the fast tier does not resolve a *call* through `pkg.analysis.b.f()` (R1-C71).

## [0.0.22] - 2026-10-15

**`pack` was measured against git history for the first time, lost to grep, and was changed until it
did not.** Schema unchanged (**0.13**, eleventh release running). **`ANSWER_FORMAT` 1 → 2, and only
`pack` changed shape** (R1-C65, R1-C66); every other answer changes by its trailer alone (`_answer
format 2 · schema 0.13_`). **A seeded `pack` now walks both ways by default** — the same request returns
different items than in 0.0.21. New command `codemap doctor`.

- **Fewer edges on the same input is named** (R1-C59, design
  [`docs/design/completeness_drop.md`](docs/design/completeness_drop.md)). One frozen tree built by
  codmap 0.0.3 and by 0.0.21 records the **same `scope_id`** and differs by −25 `imports`,
  −28 `references`, −26 `calls`; `diff` said *that* the tool changed, never *what it lost*, and `build`
  said nothing. Now, when two graphs share a `scope_id` and a tier, an edge class that lost **≥ 3 edges
  and ≥ 1 %** is named — in `diff` among the existing differences (`completeness fell on the same
  input: calls 899 → 873 (−2.9 %), …`), and by `build -o FILE`, which reads the graph it is about to
  overwrite and warns on stderr (exit code unchanged, the build still writes). A previous graph that
  cannot be read is said to be unreadable, not treated as a first build. The counts are derived at
  comparison time; nothing is stored, so neither the schema nor the answer format moves. Measured on
  the deep tier: three builds of one tree differ by one `accesses` edge and stay silent; a deep build
  whose jedi answers nothing loses `calls 1430 → 899` and is named. Different inputs and different
  tiers are not compared — silence there means *not compared*.

- **Nested definitions are not nodes, and `dead-code` now says so** (R1-C60, design
  [`docs/design/nested_definitions.md`](docs/design/nested_definitions.md)). Mapping our ids to another
  tool's graph found 50 symbols we did not have. Re-measured with an independent AST scan on the same
  scope: **49** functions/classes defined inside a function body in the package, **none** of them nodes
  (griffe does not enter function bodies) — while consumer roots built with `--mode full` carry all
  **35** of theirs. A decorator defined inside a registering method is the usual case, and `dead-code`
  could never judge it nor said so. Declared, not changed: the report's blind-spot line names it, and
  [`docs/dead-code.md`](docs/dead-code.md) explains what is kept (calls *from* the nested body, on the
  enclosing function) and what is lost (the definition, calls *to* it). Graph bytes and the structured
  answer are unchanged; the markdown changes by that one line, so the answer-format pin was updated as
  wording and **`ANSWER_FORMAT` is not bumped for it**. Emitting them as nodes is left as an open option.

- **New: `codemap doctor` — a dependency that answers wrongly is not one that is absent** (R1-C64,
  design [`docs/design/dependency_probe.md`](docs/design/dependency_probe.md)). griffe and jedi were only
  ever checked by `import` succeeding, and a jedi that stops resolving does not fail a build: measured
  on a real tree with jedi answering nothing, `build --deep` exits 0, declares `tier: deep`, and its
  `calls`/`accesses` equal the fast tier's to the edge. `doctor` asks each dependency one question with
  a known answer, through the real pipeline — a re-export resolved to its definition (griffe), a method
  call on a local `Engine()` resolved to `Engine.run` (jedi) — and grades it `ok` / `wrong` / `absent` /
  `error` / `not-run`, with the installed version; exit 1 unless both are `ok`; `--json` for machines.
  The same probe is a suite test, which CI runs against freshly resolved dependencies on every push.
  One fact per dependency, deliberately not a benchmark. No existing answer changes.

- **`pack` says what it did with the seed, and what it can never contain** (R1-C65, design
  [`docs/design/pack_honesty.md`](docs/design/pack_honesty.md)). Measured on 0.0.21: `--seed` with an
  unknown name, a `.md` path or an attribute id returned the **global pack byte for byte**, exit 0, under
  a header naming the seed; an ambiguous name was spread over every definition silently; a seeded budget
  was topped up with symbols the seed cannot reach. Now every pack answer carries a **`seeds`** block
  (`via`, `matched`, `ambiguous`, `unrankable`, and `unresolved`), **`unreachable_from_seeds`**, and a
  **`coverage`** block naming the node kinds that are never ranked — documents, attributes, columns — and
  the direction of the walk: **with seeds, a pack holds what the seeds use; their callers are never in
  it.** If no seed resolves, the answer is a **refusal** (`{error, budget, seeds, coverage}`, CLI exit 1),
  not a global pack. Unreachable symbols are left out by walking the graph, not by reading a zero rank
  (ranks are rounded). The global pack's items are unchanged byte for byte; the seeded pack on
  `analyze_zones` lost one unreachable filler item. Usefulness is still not measured (R1-C61).

- **A seeded `pack` walks both ways by default: what the seeds use, and what uses them** (R1-C66,
  design [`docs/design/pack_direction.md`](docs/design/pack_direction.md), measurement
  [`research/pack_direction.md`](research/pack_direction.md)). Measured against git history — seed the
  pack with a changed package file on the parent's graph, count the other files that commit changed in
  its first ten — the one-way pack found **18.9 %** on 108 commits of bquant, below grep by names
  (35.4 %), and **0 %** of the co-changed tests: tests use the seed, and the walk only went the other
  way. Four two-way shapes were compared on bquant under rules written down before the run, and the
  winner checked unchanged on 83 commits of codemap's own history: **41.6 %** and **59.9 %** (one-way:
  18.9 % and 20.2 %), tests 42.6 % and 46.6 %, and the first five no worse. It is personalized PageRank
  on the usage graph with edges both ways, cut to the seed's ancestors and descendants — a *sibling*
  that only shares a dependency is not in it. New **`direction`** parameter (`both` default, `uses` —
  the old walk) on the CLI (`--direction`), serve and MCP; it is an error without seeds. The answer
  names the walk in **`coverage.walk`**, in `coverage.direction` and in the markdown header. The global
  pack is unchanged. Against grep the two-way pack is ahead on both repositories, but on bquant the
  95 % interval of the difference includes zero, so the pre-registered condition for an agent A/B
  (V4) is **not** met. `ANSWER_FORMAT` stays **2**: format 2 has never been released, and it now
  describes 0.0.22's answer whole.

## [0.0.21] - 2026-09-26

**Two gates that reported more confidence than they had, and the question for one of them came from
outside the project.** Schema unchanged (**0.13**, tenth release running); **`ANSWER_FORMAT` starts at
1** and this release is the one that introduces it, so every markdown answer gains a one-line trailer —
once. On a tree whose contract names only things that exist, nothing else about the output moves.

- **The artifact was versioned; the answer, which is what consumers diff, was not** (R1-C63, design
  [`docs/design/answer_format_version.md`](docs/design/answer_format_version.md)). `SCHEMA_VERSION`
  says whether `graph.json` moved. It said nothing in 0.0.20, correctly — the graph was byte-identical
  — while the architecture report and the gate's lines changed completely, because a cycle answer
  became a tangle. On a consumer's text diff that is the same picture as [#20](https://github.com/kogriv/codemap/issues/20),
  shipped four days earlier, where the rendering moved between runs of *one* version and nobody had
  decided anything. The only thing that told them apart was a message written by hand. Now there is
  **`ANSWER_FORMAT`** (starts at **1**), independent of the schema by design and carried on both
  surfaces: a one-line trailer on CLI markdown (`_answer format 1 · schema 0.13_`) and
  `answer_format` in every serve/MCP envelope. Bumped when the structure a consumer sees changes — a
  block appears or vanishes, a counted unit changes meaning, a verdict line changes shape — and **not**
  for wording, because a version that ticks on whitespace stops being read. A pinned hash over six
  rendered surfaces now refuses to let the shape move silently; it does not judge whether a change is
  structural, and its failure message says so. **Cost, stated plainly: this release adds that trailer
  line to every markdown answer, once.** The graph is untouched — verified byte-for-byte against
  0.0.20 on one tree (nodes and edges identical; only `provenance.tool` differs).
  [`docs/ci.md`](docs/ci.md) has the section for anyone diffing our output in their own CI.

- **A contract rule with nothing to cover was counted as enforced** (R1-C62, design
  [`docs/design/vacuous_contract_rules.md`](docs/design/vacuous_contract_rules.md)). Rename a layer,
  forget `codemap.toml`, and the gate kept printing `✅ Contract satisfied. Rules enforced: layered
  (3), independent (1), forbidden (1)` over three layers that no longer exist. The inertness is
  deliberate and stays — it is what lets a contract be written ahead of the code — but "enforced" was
  a claim of fact and it was false. The count now carries both numbers **when they differ**
  (`layered (3 declared, 0 applicable)`) and the absent names are listed; `applicability` is in the
  structured answer always, so a machine reader can tell "nothing phantom" from "this version does
  not report it". New opt-in **`no_phantom_rules = true`** makes an absent name a failure — the
  mirror of `exhaustive`, off by default so the write-ahead use does not turn red on an upgrade.
  **On a tree whose contract names only things that exist, the output does not change by a single
  byte** — verified against 0.0.20 from PyPI on a fixture and on the consumer's live tree. The
  question came from outside: a third-party repo about requirements that stop being true
  ([`research/05_curated_sources.md`](research/05_curated_sources.md) §4a), run rather than read.

## [0.0.20] - 2026-09-12

**The last of the four findings from the third-shape run, and the one that was a metric rather than a
bug.** Schema unchanged (**0.13**, ninth release running). Counting cycles by the piece is counting
paths through a knot; the knot is what a reader acts on. This changes the shape of an answer that
consumers read — `## Import cycles: N` now counts **tangles**, and the gate emits one violation per
tangle — so it ships on its own rather than folded into a larger release.


- **Cycles were counted by the piece, and pieces are combinatorial** (R1-C58, axis B4 —
  [`gaps/third_shape_2026-09-12.md`](gaps/third_shape_2026-09-12.md) §S3/§S4, design
  [`docs/design/cycle_tangles.md`](docs/design/cycle_tangles.md)). On pytest's `_pytest` — 78
  modules, the same size as the trees this project dogfoods on — the architecture report said
  **1080 / 95 001 / 464 109** cycles and took **1632 lines and 10.3 s** to say it. Those are not
  large numbers but combinatorial ones: two mutually dependent modules make one cycle, and a third
  in the same knot multiplies the paths through it. The unit of the answer is now the **tangle** —
  the group of modules that cannot be separated — with one example cycle each, the edge that holds
  it together, and its **independent loops** (`E − V + 1`), which is what was worth keeping from the
  old count: two loops sharing a module are still two problems. The same tree now reads **1 tangle,
  19 modules, 57 independent loops**, in 137 lines and 0.40 s; the gate emits one violation per
  tangle instead of 1080 lines of the same one. On small knots the new number equals the old one
  exactly (the dogfood target's 9 lazy cycles are 1 tangle of 10 modules with 9 loops; attrs' 10
  hard cycles are 1 tangle of 9 with 10), which is the property that makes the replacement a
  refinement rather than a different metric. `cycles` / `lazy_cycles` / `type_only_cycles` keep
  their place in the payload and now carry one example per tangle; `tangles` / `lazy_tangles` /
  `type_only_tangles` carry the membership. Also: a flat package (no subpackages) now **says** that
  its layer view is degenerate — "layer = module here" — instead of printing "Layers (105)" over 105
  modules and letting it read as structure. Schema unchanged (**0.13**).

## [0.0.19] - 2026-09-12

**Three packages written by other people, and three defects none of our own trees could show.**
Schema unchanged (**0.13**, eighth release running). Until today codemap had been dogfooded on two
trees, both written by the same person — so the *shape* of the input had never varied, only the
angle we questioned it from. One afternoon pointed at pytest, attrs and Pillow produced a crash, a
grade that was wrong 63 % of the time in its most confident band, and a fabricated cycle in the
number this project advertises. Expectations for that run were written and committed **before** it
(`gaps/third_shape_2026-09-12.md`): one of six controls failed, two of five predictions landed, and
four findings were on no list at all.


- **A package whose whole job is re-export broke three ways at once** (R1-C57, axis B4 —
  [`gaps/third_shape_2026-09-12.md`](gaps/third_shape_2026-09-12.md) §E1/§E10). The facade
  layout is what `pytest`/`_pytest` and `attrs`/`attr` use, and codemap **crashed on it**:
  `build attrs/src/attrs` exited 1 with `Could not resolve alias attrs.field pointing at
  attr.field`, out of griffe's stub merge, which resolves aliases — and an alias into a
  package nobody loaded raises. No graph at all, for six valid published files. The sibling
  the alias names is now loaded into the same collection and the load retried (up to eight),
  with a codemap error naming the package and the fix when it is genuinely absent; the
  sibling is **not** extracted — `attrs` builds to 42 nodes, all of them under `attrs`.
  Second, the surface: a public alias to an outside definition produced no edge, so the
  `pytest` facade reported *"1 public symbols across 1 modules"* for a package that
  re-exports 90. Such aliases are now `export` edges marked `external`, the report counts
  them (**88** on that facade), lists where each is defined, and says those definitions are
  **not judged here** — while a plain `import json` still produces nothing, because it is
  not the package's API. Third, `api-surface` now carries the build's diagnostics like every
  other report: "0 import edges … read them as unknown" is exactly what a facade produces,
  and that was the one report not printing it. On codemap's own tree and the dogfood target:
  **zero** external re-exports, not one new edge. Schema unchanged (**0.13**).

- **A `.pyi` is a declaration Python never executes — and it was read as code that runs**
  (R1-C56, axis B4 — [`gaps/third_shape_2026-09-12.md`](gaps/third_shape_2026-09-12.md) §S1,
  design [`docs/design/stub_files.md`](docs/design/stub_files.md)). On Pillow the package's
  **only** hard import cycle in 105 modules was `ImageFont → _imagingft → ImageFont`, and the
  way back was a line inside `_imagingft.pyi` — a stub for a module written in C. A stub is
  never executed, so nothing there can break on import: the most actionable number this
  project publishes was 100 % false positive on that tree. One object had three answers in one
  tool — the extractor read stubs as modules, the input manifest did not list them (so
  `scope_id`, and with it `--incremental` and `watch`, read as *unknown* on every tree that
  ships stubs), and dead-code had a third rule for them. Now: imports written in a `.pyi`
  carry `extras.scope = "stub"`, a fourth scope rather than a borrowed `type_checking`, since
  the mechanism differs and the cycle classes are named by mechanism; the cycle view groups by
  **consequence**, so a stub-closed cycle joins the "never executes" class, whose wording
  widens to *`if TYPE_CHECKING:` or a `.pyi`*; `import_map` counts the scope always, zero
  included; `.pyi` joins `DEFAULT_INCLUDE`, so the manifest describes what was actually read;
  and a dossier entry for a stub-declared symbol carries `stub: true`, because the file
  extension is not an answer. Measured both ways on frozen checkouts: Pillow hard cycles
  **1 → 0** with the cycle moving into the never-executes class (11 → 12), its manifest
  warning gone, `scope_id` stable across rebuilds — and on `_pytest`, 78 modules with no
  stubs, **nodes, edges and `scope_id` are byte-identical**. Schema unchanged (**0.13**);
  `extras.scope` gains a value, so on a tree with stubs a few edges and the `scope_id` move,
  and the first `--incremental` build after upgrading is a full one.

- **An override is reached through its base, so it cannot be graded confidently dead**
  (R1-C55, axis B4 — [`gaps/third_shape_2026-09-12.md`](gaps/third_shape_2026-09-12.md) §S2).
  Found by pointing codemap at three packages written by other people. On Pillow, **40 of 63**
  symbols graded `high` dead were `_open` implementations overriding
  `ImageFile.ImageFile._open` — which the same graph records as called from
  `ImageFile.__init__` (`self._open()`). The report's wording is a statement of fact, *"no
  inbound calls, references, or decorators"*, and it was false: 63 % of the band a reader acts
  on, on the most ordinary shape in object-oriented Python. The data was already there — 191
  `inherits` edges in that graph. An override of a **called** base is now `low` ("reached by
  dispatch, not by name"); an override of a base that is itself uncalled here is `medium`
  ("dead only if the base is"); everything else keeps the old grade and the old wording.
  Measured both ways on one tree each: Pillow `high` 63 → **15**, codemap **31 → 31**, the
  second dogfood target **2 → 2** — neither of our own trees carries the shape, which is why a
  month of dogfooding never produced it. The walk is transitive and prefers the ancestor that
  is actually called; the first version stopped at the nearest declaration and graded a
  dispatched method `medium`, which the guard caught. Schema unchanged (**0.13**); no graph
  bytes move — grading lives in the answer layer.

## [0.0.18] - 2026-09-12

**Two passes at one habit: an answer must say how it was narrowed, and must answer the same way twice.**
Schema unchanged (**0.13**, seventh release running) and no graph bytes move — a rebuild of the same tree
is byte-identical in nodes and edges. The first item came from counting our own defects rather than from a
report; the second came from a consumer the day after, and found the axis that count had missed.

- **One graph, one rendering — whatever the hash seed** (R1-C54, [issue
  #20](https://github.com/kogriv/codemap/issues/20)). The lab raised their pin to 0.0.17, found the graph
  byte-identical as promised, and found the *printed cycle chains* different between runs — three
  renderings of one graph. They nearly logged it as a behavioural change in the release, which is the
  expensive part: the defect imitates one, and codemap's own release check compares the output of two
  published versions on one tree. `nx.simple_cycles` enters a cycle wherever its traversal does (hash
  order), and the sort in `arch.py` only looked like canonicalisation — the key moved with the rotation.
  Cycles are now rotated to start at their smallest node and sorted, **at the source** in `query.py`:
  measuring showed three consumers drifting, not one — `check`, `report architecture`, and the structured
  `architecture` answer the MCP tool returns — so fixing it where the report pointed would have left the
  machine-readable answer broken. Guarded across eight hash seeds in separate processes, over seven
  surfaces including the three that were already stable. Schema and graph bytes unchanged.

- **Every narrowing declares itself — the audit, not another instance** (R1-C53). Eight of the twelve
  fixes R1-C41…R1-C52 turned out to be one defect (an answer narrower than it looks, silent about it),
  and four of the last five were found by a consumer rather than by us — so the mechanism got closed
  instead of the next instance. Seven classes of narrowing are now enumerated (`limit`, `filter`,
  `scope`, `bound`, `tier`, `edge-class`, `definition`), all 31 ops are classified in a published matrix
  (`docs/design/narrowing_audit.md`), and two guards read the ops' own source so a new narrowing cannot
  join without declaring itself. Four undeclared ones were found by measuring and closed: `columns`
  returned **331 of 1057** keys as a bare list (now a `filter` block with `basis`/`total`/`dropped`),
  `communities` and the entry-point listing judged one provenance root in silence (new `scope` block:
  `{root, judged, not_judged}`), and `export mermaid --scope` cut a diagram from 144 lines to 47 with no
  marker (now a `%% scope:` line, ignored by mermaid's renderer, visible in the source). The
  string-keyed column ops stopped borrowing the words "lower bound": they are an **over-set**, and
  telling a caller to widen when it must verify is its own defect. Schema unchanged; `result` shapes
  unchanged — the new blocks are additive to the envelope.

## [0.0.17] - 2026-09-12

**Three defects a consumer found while checking our own measurement.** Schema unchanged (**0.13**,
sixth release running) and no graph bytes move — a rebuild of the same tree is byte-identical in nodes
and edges, so bumping the pin re-extracts nothing. All three came from one message on
[issue #19](https://github.com/kogriv/codemap/issues/19): the flow defect they filed, plus two they
found on the way and reported rather than worked around.

- **A library had no entry point, and the better tier answered emptier** (R1-C50, [issue
  #19](https://github.com/kogriv/codemap/issues/19)). `entry_points` asked for in-degree zero across
  the whole graph, so the one function a user enters a package through was disqualified by being
  used — 43 calls, all from `tests`/`examples`/`scripts`/`research`. On the deep tier the chain above
  a node closes, the node stops being a head, and `report impact` answered *"step 3"* on fast and
  *"no entry point reaches it"* on deep — same tree, same version. In-degree is now counted **within
  the root** (a call from a consumer root is a use, not an internal caller); each entry lists the
  outside roots that enter it (`entered from tests ×37`), which is the evidence the old rule read as
  a disqualification; and the empty answer names its kind — including **"the nearest head is at step
  N, re-run with `--flow-depth N`"**. The note now warns in both directions: an unresolved caller
  inflates the entry-point count, and resolving one *removes* an entry, so a more complete graph can
  answer with fewer flows. Reported by the dogfood target while verifying our own measurement.
- **A filter is partiality too, and it now declares itself** (R1-C51, same issue). `callers(symbol,
  min_confidence="exact")` returned a bare `[]` for symbols called on every run through a factory:
  of the 25 symbols a registry fan-out reaches on the dogfood tree, **13 have no `exact` caller at
  all** — every strategy method. The envelope carries a `filter` block — `{min_confidence, returned,
  total, dropped, by_grade}` — whenever the op accepts the filter, including when nothing was
  dropped, in the shape R1-C28 already uses for limits. `by_grade` is the composition of the
  *unfiltered* answer, so an empty result reads as "called, but only through routes you excluded".
- **`diff` judged the consumers' API, not the package's** (R1-C52, same issue). `diff_api` filtered
  on visibility alone, so on a repo-scoped graph public test functions counted as added API — **40 of
  47** in the reporter's release-gate run, which made `--exit-code` a gate on test churn. It now
  compares one provenance root (default `core`) and states what it did not judge; `root=None` opts
  back into everything. Single-package graphs are unaffected but for the new scope line.

## [0.0.16] - 2026-09-07

**Two questions the graph could answer and did not: where in a scenario a change lands, and what found
each edge.** Schema unchanged (**0.13**, fifth release running) and **no graph bytes move** — a rebuild
of the same tree after these changes is byte-identical in nodes and edges, so nothing needs
re-extracting; bump the pin and the new answers are there. The first release since 0.0.12 that comes
from our own reading rather than a neighbour's issue: both items were logged on 2026-09-01 while
measuring OntoIndex, and both turned out to need less than the entry that proposed them.

- **Every edge says what found it, and what that route is worth** (R1-C39). The route was already on
  the edge — `extras.resolution`, six distinguishable values on `calls` alone — but six modules emitted
  those values and nothing enumerated them, so a new or mistyped one shipped in silence; and nothing
  said what a route is *worth*, so an edge found by reading an import binding and an edge produced by
  fanning a factory across a registry family read identically. The vocabulary is now closed in
  `model.RESOLUTIONS`, guarded in both directions (an unknown pair fails; so does a declared row that
  stops appearing), and each pair carries a **grade**: `exact` (a binding read from the source),
  `inferred` (a type-inference engine — precise, but one deep build is a sample), `heuristic` (a name
  match, not a binding). An ordinal, never a probability. New: `callers` / `callees` take
  `min_confidence`, `stats` reports `confidence.by_grade` / `by_pair`, and `report behavior` grades its
  call edges. The grade is **derived, not stored** — schema unchanged (0.13), and a rebuild of the same
  tree is byte-identical in nodes and edges. Measured on bquant: 5533 exact / 49 heuristic / 3021 edges
  with no route at all; across the 25 symbols a registry fan-out reaches, `callers` returns 50 and
  `callers(min_confidence="exact")` returns 1.

- **`impact` says which flows the change lands on, and at which step** (R1-C40). codemap had both ends
  — `impact` walks inbound ("who references this"), `flows` walks outbound ("what a call sets in
  motion") — and nothing joining them, so the question asked *before* a change ("what stops working, and
  where in the scenario") had no answer. `report impact` gains a **Flows reached** section, and the json
  / MCP / serve payloads a `flows` block: per entry point of the root, the shortest number of call steps
  to the symbol or one of its members. Called *reached*, not *broken* — the graph knows the symbol is on
  the path, not what an edit does to it. Three partialities are stated separately rather than left to be
  inferred from a short list: `non_call_refs` (a reference arriving by import / inheritance / decoration
  / attribute cannot appear in a flow at all), `beyond_depth` (entries that reach further than the bound
  — counted, not dropped), and `in_call_graph: false` ("nothing to say", which is not "nothing reaches
  it"). Schema unchanged (0.13). Measured: the reverse walk agrees with the forward `flows` on 1324
  (symbol, entry) pairs of bquant and 252 of codemap, 0 mismatches.

## [0.0.15] - 2026-09-07

**A rule that ran names itself.** Schema unchanged (0.13); no graph bytes, one line of `check` output.
Reported by the consumer the day they took 0.0.14 and enabled the rule it added.

- **A rule that ran names itself.** `no_type_only_cycles` was enforced but missing from `check`'s
  "Rules enforced" line, and a contract holding only that rule printed `Rules enforced: .` — reported by the
  consumer the day they took 0.0.14. The R1-C30-f2 defect from the other side: there a reader concluded more
  than was checked, here less. A guard test now walks the contract's own fields, so a rule added later
  without a line fails the suite.

## [0.0.14] - 2026-09-07

**A cycle has three kinds, and the second rule stops refusing the typing idiom.** Schema unchanged (0.13);
no graph bytes move — the change is in how cycles are classified and which rule judges which. From the
second half of issue #18, filed by the one consumer of three running both cycle rules.

- **A cycle has three kinds, and `no_lazy_cycles` no longer refuses the typing idiom** (R1-C49,
  issue #18). 0.0.13 moved a `TYPE_CHECKING` cycle out of `no_cycles` and into `no_lazy_cycles`, where the
  one consumer running both rules met it again: one red became another. Cycles are now partitioned by the
  weakest scope that closes them — eager, lazy (needs a function-local import; runtime coupling), type-only
  (needs an import under `if TYPE_CHECKING:`; no runtime dependency at all) — and the third kind has its own
  opt-in rule `no_type_only_cycles`, off by default. Every report prints all three counts, zero included.
  **Behaviour change:** a contract with `no_lazy_cycles = true` no longer fails on a type-only cycle; add
  `no_type_only_cycles = true` to keep gating it. A pair also coupled at run time stays *lazy*, so the type
  layer cannot be used to launder coupling. Measured: bquant 0 eager / 9 lazy / 1 type-only (0 / 10 on
  0.0.13); codemap 0 / 0 / 0 with one `TYPE_CHECKING` import.

## [0.0.13] - 2026-09-06

**A third import scope, and a merge that no longer depends on arrival order.** Schema unchanged (0.13);
`extras.scope` gains the value `type_checking`, so one edge of the dogfood tree changes bytes — the one that
kept its `no_cycles` gate red. Both fixes came from the neighbours' issues (#17, #18), each measured on the
tree it was reported from.

- **An import under `if TYPE_CHECKING:` is a third scope, not an eager edge** (R1-C48, issue #18). It
  carries `extras.scope = "type_checking"`, is excluded from `no_cycles` and the import-cycle list, joins
  the lazy cycles when it closes one, and is counted in `import_map.type_checking` always, zero included;
  `check`'s scope line says how many were read. Recognised narrowly: the bare name, an attribute named
  `TYPE_CHECKING`, `not`, `else`; a compound test stays eager. The dogfood target's gate was red on its
  one such import and could not be made green without rewriting correct code.

- **`--repeat` merge: a tie between two variants of one key is broken by a total order, not by which
  sample arrived first** (design D10, codemap#17). Three places chose "the first run's"; a synthetic tie gave
  three graphs from six permutations of the same three samples. The same samples in any order now merge to
  the same bytes, pinned in the suite with that tie as the positive control. On eight live samples of the
  dogfood tree no key had two candidates and 48 input orders gave one graph before and after — same hash.

- The consumer's three colliding pairs from a third tree (codemap#17 — a read and a write, an annotation
  and a name, a dict-literal and a subscript) are now fed to the `--repeat` merge literally; no code change,
  the per-class key already kept all six, and the test fails under a `(type, source, target)` key.

## [0.0.12] - 2026-09-04

**An empty answer says which kind of empty it is, and the incremental chain stops sampling once.** Schema
unchanged (0.13); no new graph bytes — everything here lives in the answer envelope, the incremental path and
the CLI. Two measurements behind it: a probe that read eighteen honest-looking empty answers as data, and
twenty real commits replayed as incremental ticks.

### Added

- **`--incremental --repeat N` and `watch --repeat N` (R1-C47).** R1-C43 door (2) asked for a periodic full
  rebuild with N justified by measurement. The measurement — twenty real bquant commits replayed as
  incremental ticks, three chains against a fresh `--repeat 3` build of every commit — refuted it: a chain
  with a `--repeat 3` base missed 6 edge-ticks, the same chain with a full `--repeat 3` every fifth tick
  missed 10, a chain with a single-sample base missed 16, and the edge its base lost at tick 0 was still
  missing at tick 20. Every miss traced to a single jedi sample somewhere in the chain — the base, the
  fallback full build that a 63-module commit forced on tick 3, or the recompute of the touched modules;
  none to age. So the chain now samples N times at all three places: the fallback is a full `--repeat N`
  build, and each tick's recompute runs N fresh interpreters restricted to the affected modules, merged,
  then spliced as before. N is a property of the chain — recorded in `provenance.samples.runs`, and a
  request with a different N restarts the chain from a full build (`reason: samples-changed`), so every
  `extras.seen` in the graph means "k of the same N". This revises 0.0.11's D8, which made the two flags
  exclusive on a reason that only holds when N changes.
  Measured on the same replay: the new chain missed **3** edge-ticks against 6 / 10 / 16, the fallback tick
  was a full `--repeat 3` build, and an ordinary tick took 11–28 s with three interpreters in parallel.

### Fixed

- **An empty answer now says which kind of empty it is (R1-C44).** `impact` on a symbol the graph does
  not hold used to answer `risk: "none"` — an affirmative "nothing depends on it" about a name the tool
  had never seen — and `callers`/`callees`/`flows`/`accessors`/`tests`/`query` returned an envelope
  byte-identical to the one for a real symbol nobody references. `canonical_info()` had computed "no such
  symbol"; `handle()` discarded it with a truthiness test. Now every resolving op carries
  `resolved: {input, id: null, found: false, …}` for a ghost (`ok` stays true — the question was
  well-formed and this is the answer), a found resolution says `found: true`, and `Query.impact` answers
  `risk: "unknown"` with a reason. Found from our own measurement mistake: a probe searched `bquant.…` on
  a graph rooted `target.…` and read eighteen honest-looking empty answers as data.
- **`query` by full id opened an empty dossier.** `find` matches short names only, so the id an agent
  gets back from `search` — the F23 case, fixed for `impact` in 0.0.4 — found nothing here. The dossier
  now resolves through `canonical_info` before concluding "no such symbol".
- **`accessors` carried no `epistemic` block at all.** It reads `accesses`, modelled best-effort. The
  partial-op set is now *derived* from a table of which edge classes each op reads, as is the set of ops
  that must name the incremental splice: on a `tier: deep` + `incremental: true` graph those ops add
  `epistemic.splice` (the first `reason` is kept — a different fact); a deep graph older than the field
  gets a quieter wording that says what is unknown. `model.SPLICED_EDGE_TYPES` is the one list both the
  incremental build and the serve layer read.
- **Three side fixes.** `build --incremental`'s help said "Identical to a full build" without a tier —
  the last live copy of the claim R1-C43 refuted for deep; `--incremental` with `--consumer/--docs` was
  swallowed silently and now prints a note; `build`'s help and README say node ids start with the package
  directory's name, because a copy under another name answers to that name.

## [0.0.11] - 2026-09-04

**A deep build is one sample with a measured share, and "build again" now says how many times.** Schema
unchanged (0.13) — two new open `extras` keys (`seen`, `shadows`) and one provenance field (`samples`).
Raised by the second target (issue #16): 175 full deep builds of one tree, a real edge present in **75 %**
of them, and two asks. Measured here on the same frozen tree, eight full builds: 13 674 of 13 675 edges
identical in all eight, the one exception the same `accesses` edge (5 of 8), nothing unstable outside the
two jedi passes, and the union of any three builds equal to the union of all eight in 55 cases of 56.

### Added

- **`codemap build --deep --repeat N`** — N independent samples, each in a fresh interpreter, unioned
  into one graph (R1-C45, design D7–D9 in `docs/design/deep_tier_union.md`). The merge key is **per edge
  class**, not `(type, source, target)`: inside one build 96 such triples legitimately carry two records
  (a read and a write of one attribute; a `construct` write and a `deep` write from two sites), so
  `accesses` edges are matched on their full key, while a behavioural `calls` site — resolved jedi-first
  with a fast fallback, so the same site can come out `deep` or `imported` — is matched on
  `(source, target, via)` and the `deep` variant wins whole. An edge seen in fewer than N runs carries
  `extras.seen: k`; node counters keep the run that resolved the most sites. `provenance.samples`
  records `{"runs": N}` on **every** build (fast tier included — one sample is a fact about every graph
  ever built) and adds `"unstable": K` only when N ≥ 2, because it cannot be measured from one run and
  absent must mean *unmeasured*. Refused out loud, exit 2, on the fast tier (byte-stable already) and
  together with `--incremental` (a spliced graph cannot be resampled). `refresh` replays the flag from
  the sidecar. This reverses one line of our own D6 ("still a sample, at N× cost"): the first half stays
  true, the second was a price, not an argument.
- **The deep-tier note names the share and what N does to it.** On a one-sample graph: "a real
  `accesses` edge was present in 126 of 168 full builds (75 %): one build misses such an edge about 1
  time in 4, two builds 1 in 16, three 1 in 64". On a union graph: how many runs, how many edges carry
  `seen`, and the residual 0.25^N — stated as *measured on one tree for one edge*, never as a property
  of the tier. `codemap diff`'s caveat now says how many samples each side unions.
- **A name defined twice in one scope is a certain finding** (R1-C46, `docs/design/shadowed_definitions.md`).
  The consumer saw a `contains` record twice; behind it a method their class defined twice. Reproduced on
  a toy package it was worse than the duplicate: griffe keeps the last body silently, and the behavioural
  walkers visited **both** bodies and attributed both to the one node — a `calls` edge from code that can
  never run, so `impact` on its callee answered "one caller". Now only the body that can run is walked,
  the survivor carries `extras.shadows` (the shadowed line numbers), consumer roots emit one node and one
  edge, a use inside the dead body is not a use, and `report dead-code` lists it under **"Shadowed
  definitions — certain"** ahead of the graded candidates. Exempt by decorator, never by guess:
  `@overload` before the implementation, `@x.setter`/`.getter`/`.deleter`, `@f.register` and the
  singledispatch `_`; a definition under `if`/`try` neither shadows nor is shadowed.

### Fixed

- In-process repetition of the jedi layer is **not** the regime the 75 % was measured in: eight passes in
  one interpreter came in correlated streaks (1 | 2–6 | 7–8). The first draft of `--repeat` did exactly
  that and was replaced before it shipped by one interpreter per sample, run concurrently — the consumer
  measured 8 parallel builds against sequential ones at the same share.

## [0.0.10] - 2026-09-03

**An incremental deep graph no longer passes for a full one.** Schema unchanged (0.13). Nothing about what
codemap extracts changes here; what changes is that a graph built with `--incremental` says so, and a deep
one carrying spliced regions says what that costs the reader. Every build now writes
`provenance.incremental` — `false` included, because a missing field means *unknown*, not *full*.

### Fixed

- **The 0.0.9 note said "call edges"; the measurement says "jedi-resolved edges".** Re-checking the research
  track's published numbers against the tier noise it had just documented turned up a third tree where the
  flap moves an **`accesses`** edge, not a `calls` one — the attribute layer goes through jedi too. The
  diagnostic and the `diff` caveat now say what was measured, and carry both trees' numbers instead of one.
  (Same pass, the other direction: the cross-tool caller sets those numbers rest on came back **57 and 78 in
  all three builds** while the graph around them did not — the claim was checked rather than lucky.)

- **`--incremental` does not inherit the deep tier's noise — it freezes it, and goes blind to it (R1-C43).**
  Schema unchanged (0.13). This came out of our own "not checked" list: the R1-C42 gap ended by naming the
  question, and the same sentence went to a consumer as a *named but unmeasured* hypothesis. Measured now, on
  an 88-module package where eight full deep builds of an unchanged tree give **three** distinct artifacts and
  one real `accesses` edge is present in 6 of them:

  - **The sample is frozen.** From a graph missing that edge, five consecutive incremental builds recovered it
    **0 times**; full builds of the very same tree recovered it **5 of 5**. So "build it again and see" — the
    remedy 0.0.9 published for tier noise, and the one we sent the consumer — does nothing under
    `--incremental`. The reverse arm holds too (3 of 3 keep an edge they had): the splice adds no noise of its
    own, it preserves someone else's.
  - **The miss defends itself.** The invalidation rule reads the *old* graph, so a missing edge is a missing
    reason to recompute. Proven by contrast: the same edit to the module owning the target invalidated the
    writing module when the edge was present and did **not** when it was absent — the two modules are not
    import-linked, so that rule was the only route.
  - The hypothesis's own caveat — "until that module changes again" — was **too mild**: a re-resolved module
    is a fresh sample, and the edge came back in only 4 of 9.
  - **And a module that *is* recomputed is recomputed no worse.** The first pass left a signal that it might
    be — the best state was reached 0 times in 9 incremental recomputes against 4 of 8 full builds — and that
    signal was **ours, and wrong**. Closed with 24 paired samples, each arm building the *same* tree state:
    the best state comes up **5 of 24 on both sides**, mean resolved 11.83 against 11.96, sign test over the
    17 discordant pairs `p = 1.000`. The first sample had been drawn *by the defect it was measuring* — the
    recompute was triggered through the invalidation rule that reads the old graph, so it only ever sampled
    runs where the edge was still there. This matters for what the entry above claims: the harm is entirely
    in **not recomputing**, not in recomputing worse, and until this run the two were indistinguishable.

  **Shipped: disclosure only.** `provenance.incremental` is written by every build, `false` included (absent
  means the graph predates the field — *unknown*, not *full*), and a deep graph carrying spliced regions gets
  an `incremental_deep_splice` **note** that says outright not to re-test by rebuilding incrementally. The
  fast tier is excluded: byte-identity to a full build is pinned there, so there is no sample to freeze.

  **The obvious fix was measured and rejected**: refusing to splice any module that admits `unresolved > 0`
  captures **69 of 88** modules (78%), above the full-rebuild threshold — the rule degenerates into a full
  rebuild. It cannot be narrowed either, and that is structural: `unresolved` *means* the target is unknown,
  so the set cannot be indexed by the changed module, which is exactly what the rule needs. The two doors that
  would close it (a periodic full rebuild; refusing to conclude *absence* from such a graph) are BACKLOG
  R1-C43.

  **Corrects four of our own claims:** R1-C9's acceptance bar was stated without a tier ("byte-identical to a
  full rebuild" — unreachable on deep, where two full builds already differ), so the suite now pins the two
  halves separately: the **content** matches a full build, and the **artifact does not present itself** as
  one. `docs/incremental.md` said the deep path "introduces no divergence of its own" — refuted above. And the
  R1-C9 test docstring still carried the cache-warmth cause that R1-C42 refuted the day before: yesterday's
  correction was grepped for in the docs, not in the tree. And the fourth is the signal above, published in
  the gap as a signal and retracted by our own follow-up run a day later. +13 tests.
  [Measurement](gaps/incremental_noise_persistence_2026-09-02.md).


## [0.0.9] - 2026-09-02

**A limit that lived in a comment in a CI workflow is not a disclosed limit.** Schema unchanged (0.13).
Nothing about what codemap extracts changes here; what changes is that a `--deep` graph now tells you what
kind of artifact it is.

### Fixed

- **The deep tier is not byte-stable, and only the CI workflow said so (R1-C42).** A second target built the
  same unchanged tree seven times and lost a real `calls` edge — resolved through `getattr` — in one of them:
  9524 edges against 9523. They had briefly read that as a regression between two releases, which is exactly
  what the docs invited: README said "deterministic" with no tier attached, `docs/ci.md` said the limit was
  "documented in provenance.md", `provenance.md` said the opposite in the general voice, and the one place
  that did name it (`docs/incremental.md`) gave a cause — jedi's cache warmth — that this measurement
  refutes.

  Reproduced here on a different tree: ten deep builds of an unchanged tree produced **two** distinct
  artifacts (7 and 3), differing in two per-symbol call counters out of 2133 nodes and no edges — one call
  moving between `external` and `unresolved` while `out` and `resolved` held. Localized to three method
  calls whose receiver type jedi types in some runs and not others. Five external explanations were tested
  at ten runs each and refuted: hash-seed randomization, jedi's and parso's on-disk caches, jedi's compiled
  subprocess, the garbage collector, and address-space randomization. The mechanism, as far as we took it,
  is jedi's per-script execution budget — an inference that runs out of it returns no values, and no values
  is indistinguishable at our boundary from "nothing to find", so the call is recorded `unresolved`. Why the
  budget consumed before a given call site differs by exactly one between processes we did not establish,
  and the gap says so.

  So the fix is disclosure, not a claim to have made jedi deterministic. Every `tier: deep` graph now
  carries a `note` (never a warning — the graph is a correct sample of a slightly fuzzy function, and
  nothing in it is invalid) stating the measured numbers. `codemap diff` prints the noise floor above the
  verdict when both sides are deep: `comparability()` grows a `caveats` list, kept separate from
  `differences` so that a pair of deep graphs stays *comparable* — refusing would be wrong — while a
  genuine incomparability is never softened by it. README, `provenance.md`, `ci.md`, `attribute-edges.md`
  and `incremental.md` now carry the same numbers, and `ci.md` names its own false cross-reference rather
  than quietly repairing it.

  Anything that must be reproducible byte-for-byte belongs on the fast tier, which is byte-stable and is
  a subset of the deep tier by construction — the CI gate loses nothing by staying there.

## [0.0.8] - 2026-09-02

**The artifact that answers "what exactly was analyzed" could answer wrong, in silence.** Schema unchanged
(0.13); an existing graph still says what it said, but it carries no record of whether its manifest matched
it, so rebuild if you rely on `scope_id` as an identity or as a cache key.

### Fixed

- **In git mode the input manifest described a different input than the graph was built from (R1-C41).**
  Reported by the second real target ([#15](https://github.com/kogriv/codemap/issues/15)) beside a fix they
  had just confirmed, as the point that fix does not close: their sidecar listed 47 files with a `git_blob`
  and a `sha256` on each while the graph carried 48.

  Measuring it made the defect wider than the report — no decoy directory is needed. The manifest enumerated
  the **tracked** set (`git ls-files`) while the extractor walked the **filesystem**, so a module that
  exists and has not been `git add`ed, or one your `.gitignore` excludes, was in the graph, absent from
  `scope.files`, and moved `scope_id` not at all: two graphs with different content came back carrying the
  same input identity. The conservation law stayed silent and was right to — the extractor's own count and
  the graph agree, and the manifest is not in that comparison. In fs mode the two sides agree by
  construction, which is why a non-git tree never showed this.

  It is not a reporting nicety. `scope_id` is the cache key for `build --incremental` and the `watch` probe:
  the measurement returned `unchanged: 0 module(s) recomputed` over a file that had just grown a new symbol.
  The design had named the limit and delegated it to an `include` overlay that was never cut — in git mode
  `include` filters *after* `ls-files`, so it can drop a file and can never add one.

  Three parts. **Enumeration** now adds `git ls-files --others --exclude-standard` — exactly what `git add .`
  would stage; those records carry `tracked: false` and no `git_blob`, and every git-mode record states
  `tracked` either way, because a missing key is not a statement. **Membership** is checked rather than
  trusted: every file in the graph must be one the manifest lists, and gitignored files stay outside the
  manifest on purpose — if `.gitignore` says a file is not part of the tree, the manifest does not overrule
  it; the graph says so out loud instead. **The result travels in the graph**
  (`provenance.inputs.unlisted`, beside `skipped`), because build-time stderr never reaches whoever reads
  the artifact an hour later; `count: 0` is written, and the field is *omitted* when no manifest resolved,
  since that is unknown rather than clean.

  Measured: the untracked module now enters the manifest, moves `scope_id`, and is recomputed incrementally;
  a clean tree resolves to the **identical** `scope_id` under old and new code; the pinned research
  benchmark re-materializes unchanged. The trap the design did not foresee, found before the check was
  written: the two sides do not share a path origin, and comparing them as they stand called 2 of 2 files of
  a healthy `src/` layout unlisted.

## [0.0.7] - 2026-09-01

**A same-day patch for the one thing 0.0.6 added.** Schema unchanged (0.13), no rebuild needed; if you are
on 0.0.6 and do not run a warm server, nothing here reaches you.

### Fixed

- **The restart warning 0.0.6 shipped could never fire (R1-C38-f1).** `Session._tool_drift` read the
  installed version through `tool_version()`, which is `lru_cache`d and first called at import by
  `codemap/__init__.py` — the same call that sets `codemap.__version__`. Both sides of the comparison were
  therefore the same cached value, in every process, forever: `tool_restart_needed` was unreachable code
  wearing a passing test suite. Found on the release verification, by driving the published wheel through
  the scenario the feature exists for — start a server, change the installation under it, ask `stats` —
  which is the first time anything had asked *can the condition arise*, as opposed to *is the arithmetic
  right*. The installed side is now read fresh on every call (`provenance.installed_version()`, measured:
  an upgrade mid-process **is** visible to a fresh `importlib.metadata.version()`); `tool_version()` keeps
  its cache, because a build must stamp one version into everything it writes. The regression test changes
  only the installation — nothing about the process is patched — and is red on the 0.0.6 wiring.

  Worth stating plainly, since 0.0.6's own headline was *a check that has never been fed the thing it must
  reject is not a check*: the release that said that shipped one. Its two tests patched
  `codemap.__version__` to force a disagreement the real code could not produce.

## [0.0.6] - 2026-09-01

**A release about the evidence, not the behaviour.** One item changes what the tool *does*; the other three
change what is *known* about it. No schema change — graphs stay 0.13 — and, unlike 0.0.5, nothing here
alters what a graph says, so an existing artifact does not need rebuilding.

The thread: **a check that has never been fed the thing it must reject is not a check.** Six contract rules
had a violation test each, on hand-built three-node graphs — the arithmetic proven, the path that runs in
production not. A target guard shipped in 0.0.5 with no direct test of the one decision it makes. A defect
the consumer was told could not be reproduced without their tree, which a synthetic layout reproduced —
and the reproduction was worse than the report. The one new behaviour comes from the same place: a warm
server was answering in the shape of code it no longer ran, and nothing in the answer said so.

### Added

- **A warm server says when it is running code the installed distribution has moved past (R1-C38).**
  `reload` refreshes the graph; nothing refreshes the code. Found while closing an unrelated debt: a server
  started before R1-C33 served a freshly rebuilt graph — `reload` reported 4656 → 4743 nodes and the
  schema-mismatch diagnostic cleared — and returned dossiers without the `signature` the artifact contained,
  with nothing in the answer to say why. `stats` and `reload` now carry a `tool_restart_needed` diagnostic
  when the version loaded at import differs from the one the installed metadata reports at call time. It is
  R1-C25 one level up: there the graph's schema and the tool's shared a field, here the process's code and
  the installed code.

  **Correction, same day:** as shipped in 0.0.6 this diagnostic could not fire at all — both sides of the
  comparison read the same cached value. Fixed in 0.0.7 (R1-C38-f1); on 0.0.6 the feature is absent rather
  than wrong, and nothing else in the release is affected.

### Changed

- **Every contract rule is now mutation-tested on a real tree (R1-C37).** The method is the lab's: they
  did not believe a green `no_lazy_cycles` gate, put one lazy import back, and watched it go red. Each of
  the six rules already had a violation test — on a hand-built three-node graph, which proves the rule's
  arithmetic and nothing about the path that runs in production. The dogfood test runs the real tree and
  asserts green, which is the shape of evidence that method rejects. Now: one copy of codemap's own
  package, and per rule, green → one changed line → red naming the added edge → restore → byte-identical,
  each under a contract holding only the rule under test. Two things fell out: `Violation.modules` on a
  cycle carries rendered paths (`a → b → a`), not module ids, and a baseline for `exhaustive` has to name
  all sixteen real components, not the ten `codemap.toml` declares for a reader.

- **On a flat layout, R1-C36 merged two trees rather than substituting one (R1-C36-f2).** Told the lab this
  case could not be reproduced without their tree; it can — a synthetic namespace layout is enough. Measured
  against the released 0.0.4: with a same-named directory in the working directory, the graph came back as
  the **union** of both trees, because namespace packages are additive and griffe merged the parts it found.
  Harder to notice than the substitution: node counts go up rather than sideways, and every symbol in the
  graph is a real symbol from a real file. Fixed by the same change; pinned by a test.

- **The R1-C36 target guard is tested on a namespace package assembled from several directories
  (R1-C36-f1).** The requested directory being *one of* the parts is a legitimate resolution; a build
  passes one `search_paths` entry, so no end-to-end test could have caught a guard that rejected it. The
  decision now lives in `_assert_is_the_target()` and is tested directly, including that an empty answer is
  not a mismatch — "griffe said nothing about the file" is not "griffe named the wrong file".

## [0.0.5] - 2026-08-31

**A correctness release: three of its four items were found by looking, one was reported.** No schema
change — graphs stay 0.13 and a 0.0.4 graph is still readable — but rebuild, because two of these fixes
change what a graph *says*.

The thread running through all four: **the tool answered, the answer was well-formed, and nobody could tell
it was wrong.** A signature that could not be called. A gate that found no contract and did not say where it
looked. A build that analysed a package other than the one it was given. In each, the failing output is
shaped exactly like the succeeding one — which is what stops a reader from checking it. Three of the four
were found while doing something else, and the one deliberate hunt (verifying a new rule on a real pair of
releases) is what surfaced the worst of them.

### Added

- **The declared signature travels with the `query` dossier (R1-C33).** The question after "where is it"
  is "how is it called", and `Node.signature` was already in the graph — getting it meant a second op.
  A function match now carries `signature`; a class carries `constructor` (its own `__init__`, under its
  own name, never dressed up as a signature the class does not have); a symbol marked deprecated carries
  `deprecated`. An inherited constructor is not resolved, and a field with nothing to say is absent rather
  than `null` — "we did not look" must not be spelled the same way as "there is nothing there".
  `signature` is how a symbol is *declared*; `call_contract` remains the answer to how it is *called in
  fact*, per call site.

  It came from auditing the "what we'd take" list of the CodeGraph разбор, where this item had been
  recorded three days earlier and never carded — a list without status reads as done. Taking it is what
  surfaced R1-C34 below.

### Fixed

- **A build could silently analyse a different package with the same name (R1-C36).** `griffe.load` defaults
  to `try_relative_path=True`, which reinterprets the module *name* as a path relative to the current
  directory and wins over the `search_paths` codemap passes. Run from a repo whose root holds `pkg/`,
  `codemap build /elsewhere/pkg` analysed the local `pkg` — exit 0, no warning, a complete graph of the
  wrong code. It hides wherever the two coincide (your package, your repo root) and appears exactly where
  the difference matters: a tag archive, a worktree, a copy — that is, in any two-snapshot workflow, which
  is what `codemap diff` exists for. A release gate comparing two such graphs reports "no API changes"
  every time. Found while verifying the new `apidiff` rule on a real pair of release tags, whose two graphs
  came out with identical node ids and an identical edge count across nine changed files.

  The name now resolves through `search_paths` only, and a resolved path outside the requested directory
  raises instead of being used. The absolute paths that appeared in `file` were a symptom of the same
  thing (D5: the artifact carries no absolute paths).

- **`check` names the file it looked in, and says that a miss exits 0 (R1-C35).** Reported by the lab as a
  lost minute: they reached for `check --config codemap.toml`, which is not a flag, and the reply — "No
  `[architecture]` contract found in codemap.toml" — reads the same whether the project has no contract or
  the command ran one directory away from it. Both exit 0. The default is right (a project without a
  contract must not fail), so what changed is the output: the absolute path it searched, the fact that this
  is a success exit, and the names of `--require-contract` and `--root`. `contract_path` joins the JSON
  surface. Docs now carry the discovery rule beside the first example instead of forty lines below it.

- **The stored signature keeps parameter kind (R1-C34).** `*args` was rendered as a parameter named
  `args` with a default of `()`, `**kw` as `kw = {}`, and the `/` and bare `*` markers were dropped, so
  `def h(*args, **kw)` and `def h(args=(), kw={})` produced the same string and a keyword-only parameter
  read as positional — write the call the signature describes and Python raises `TypeError`. Measured on
  two trees: **62 of 435** functions on codemap (14.3%), **152 of 931** on bquant (16.3%), including
  codemap's own public `resolve_scope`, whose six keyword-only parameters were documented as positional.
  Five consumers read that string (`report api-surface`, `export ctags`, `export vault`, living-docs and
  the `query` dossier), and `apidiff` re-parses it — where the loss had silently disabled three of its own
  rules, so `def f(a, b)` → `def f(a, *, b)`, breaking for every positional caller, was classified as no
  change at all. `apidiff` now reports `param-made-keyword-only` (breaking) and the widening
  `param-made-positional` (info).

  No schema bump: the shape of the graph did not change, and neither did the meaning of the field — it was
  simply rendered wrong. **Rebuild old graphs anyway**, and do not diff a pre-R1-C34 snapshot against a
  newer one: the churn it reports is the renderer changing, not the code (`docs/api-diff.md`).

## [0.0.4] - 2026-08-29

**Two days of a second real user, and a schema bump.** Everything below is `Fixed`, and all but one item
came from someone else's tree: a lab running codemap on a **flat, 47-module** layout filed four issues in
two days, each of which turned out to be wider than reported. Schema **0.12 → 0.13**: a repo-scoped graph
now has one origin for its paths, so rebuild those (a single-package graph is byte-identical and needs
nothing).

The theme, stated once because it repeated: **three of the six defects were in presentation, not in
computation** — a gate that judged a subset and printed an unqualified ✅, a `pytest` line naming a path
that does not exist, and `--format json` answering with the whole graph. The graph was right all three
times. An answer shaped exactly like the right one is what stops a reader from checking it, which is the
same discipline as `unknown ≠ none`, applied to form instead of content.

### Fixed

- **`codemap.__version__` was a second copy of the version, and it had drifted** — it read `0.0.2` while
  `codmap` 0.0.3 was on PyPI, so every SCIP index and ctags file stamped a version the package had not been
  for a release. Graphs were unaffected: `provenance` asks `importlib.metadata` rather than reading the
  literal, which is exactly why the literal was free to rot. It now reads the same source, and two tests
  hold it there — one that the two agree, one that the installed metadata matches `pyproject.toml`.

- **`report --format json` printed the graph instead of the report** (R1-C32,
  [#14](https://github.com/kogriv/codemap/issues/14)). The format branch sat above the dispatch on the
  report kind, so the kind was never read on that path and every kind returned the whole graph —
  byte-identical for `api-surface`, `dead-code` and `architecture` alike. Found by a consumer measuring
  documentation coverage, who parsed the result without error and first assumed they had called it wrong:
  no refusal, a substitution, and it passes the "did I get an answer?" check. Every report kind the CLI
  accepts now has a structured form carrying what its markdown carries, one level deeper: `api-surface`
  yields symbols with signature, first docstring line and file; `dependencies` keeps eager and lazy cycles
  **apart** (R1-C29's distinction survives into the data, not only the prose); `dead-code` carries the
  graded candidates and the whitelist error; `behavior` the call-site aggregate; `impact` and `flows`
  return **every** definition the name matched rather than picking one. `report` over `serve`/MCP still
  answers markdown, which is its documented contract.

- **A graph had no single origin for its paths** (R1-C31,
  [#12](https://github.com/kogriv/codemap/issues/12), schema **0.12 → 0.13**). `codemap tests` ends in a
  ready-to-paste `pytest …` line; built with roots below the repo root it named a path that does not exist,
  while looking exactly like one that does. The printed path was the symptom. Each root was its **own**
  origin — core files relative to the core package's parent, consumer files relative to their own root's
  parent — so `codemap build src/pkg --consumer tests` produced `pkg/mod.py` (relative to `src/`) beside
  `tests/test_mod.py` (relative to the repo root): two coordinate systems in one graph, and nothing
  anywhere saying so. Both read as repo-relative and at most one was. The packaged dogfood could not show
  it, because there the roots sit at the repo root and the two coincide. Now every `file` is relative to
  the nearest common ancestor of the roots' parents, and `provenance.roots` records each root relative to
  that origin instead of by basename — a basename was *less* than design D5 allows ("repo-relative roots")
  and dropped exactly the segment at issue. **Where that origin is** stays out of the graph, because it is
  a machine location and the graph is the half that travels; it goes in the `*.meta.json` sidecar as
  `roots_base`, and the **local** CLI resolves the pytest line against it — printing a rewritten path only
  when the file is actually there, and otherwise naming the directory the untouched path belongs to rather
  than letting the reader discover it from pytest. Served/MCP payloads keep the graph-relative id. Also
  fixed in the same pass: a function or class under a consumer root carried `lineno` and **no `file`** (the
  reporter counted 1093 such nodes against 61 with one), so `search` answered a consumer symbol with a line
  number and no file. A single-package build is byte-identical to before.

- **A passing `check` did not say it had judged only the eager import graph** (R1-C30-f2, from the
  second target's run of the gate). `codemap check` printed `✅ Contract satisfied. Rules enforced:
  no_cycles` on a tree where `report architecture`, from the same graph, listed **48 dependency cycles
  closed only by a function-local import**. The gate's scope was deliberate (R1-C29: a lazy import is how
  an import cycle is broken, so failing a build for it would report the remedy as the bug) — the silence
  was not. It is the same property-claim-over-a-partial-view that R1-C29 had removed from the report one
  day earlier, reappearing in the gate, where it is not a sentence but an unqualified ✅ the reader
  completes into "acyclic". The reporter's summary: *it did not fail on an unexpected violation; it failed
  to fail where violations exist.* Now: the gate still judges the eager graph, a passing run **always**
  states what it did not judge and how much of it there is (including zero — the R1-C28 rule that a field
  present only when there is something to say cannot be distinguished from a build that never says it),
  the structured payload carries the same under `scope`, and **`no_lazy_cycles = true`** lets a contract
  owner take the opposite position — *a gate you walk around by making the import lazy is not a gate* —
  instead of having one chosen for them. This closes the question §7 of the R1-C29 gap doc deliberately
  left open; what §7 got wrong was assuming the reachable defect was the gating, when it was the silence.

- **A call to a re-exported name resolved to nothing on the fast tier** (R1-C30-f1,
  [#13](https://github.com/kogriv/codemap/issues/13)). Reported against R1-C30 the day it shipped, as the
  one case that survived it on the reporting tree: `import registry as _r` inside a function, six calls
  through the alias, five resolved and the sixth — the re-exported one — did not. Same alias, same
  statement. Reproducing it made the case wider than reported: the fast tier dropped **every** call to a
  re-exported name, in all four import forms, including `from pkg.api import run` where `api/__init__.py`
  re-exports `run` — the most ordinary shape in Python. The mechanism is arithmetic, not inference: the
  resolver computes `pkg.api.run`, no such definition exists (it lives in `pkg.impl`), and the soundness
  guard correctly refuses to emit an edge pointing at a non-node. The guard was right; the **lookup was
  missing** — and the answer was already in the graph, since the structural pass emits an `export` edge for
  every re-export. It is now followed, transitively and with a cycle guard, and only ever along an edge
  that exists: a name the re-exporting module does not carry stays unresolved rather than being routed to
  a plausible neighbour. **Underneath it, a second defect** that would have kept the fix from reaching the
  reporter at all: on a **flat** layout there were no `export` edges to follow — R1-C21 taught the
  `imports` pass to recognise a bare sibling and the alias pass was never given the same rule, so every
  re-export in such a tree was filed as external and vanished. Now emitted, labelled
  `resolution: "flat"` like its `imports` counterpart. Measured against a deep build from before either
  change: `calls` 986 → 992 on bquant and 502 → 521 on codemap, none lost; `references` +24 and +8;
  `export` counts unchanged on both, which is the flat rule declaring itself narrow on correctly packaged
  trees. Micro-suite gains `c12_reexport`; recall over all true edges: fast 64.7% → **66.7%**, deep 66.7% →
  **68.4%**, precision unchanged at 100%.

- **The other half of the same blind spot: a call *through* a function-local import** (R1-C30,
  remainder of [#11](https://github.com/kogriv/codemap/issues/11)). R1-C29 taught the import map to see
  `def go(): from leaf import helper; return helper(x)`; call resolution still could not, so `--deep`
  produced the `calls` edge and the **default** fast tier — the one `codemap watch` runs in a loop — did
  not. That made the reporter's asymmetry ("the call resolves, the import does not") true of deep and
  backwards on fast, where both halves were blind. The fast resolver now reads a **per-function** import
  map: a name imported inside a function is bound in that function and inherited only where Python
  inherits it (a closure sees the enclosing function's import; a class body's import is *not* visible in
  its methods). Merging these into the module map would have been shorter and would have resolved
  `helper(x)` in a sibling function that never imported it — the false-edge shape this project holds
  against tools that walk name-matched call edges, so the guard is a test, not a comment. Measured
  against a **deep build from the previous commit** as an independent reference: `calls` 962 → 986 on
  bquant and 442 → 502 on codemap itself, **84 new edges, 84 confirmed by jedi, none lost**; the
  deep∖fast gap narrowed 600 → 576 and 225 → 165. `references` grew too (the same map feeds the
  used-as-a-value layer): +9 on bquant, +1 on codemap. The banded dead-code report did not move on either
  tree — but **three symbols went from zero inbound edges to one**, and one of them is codemap's own
  `DebouncedPoller`: `codemap query DebouncedPoller` on codemap's own graph returned no `used_by` block at
  all, because the only thing that constructs it imports it inside `_cmd_watch`. The watcher this project
  shipped last week looked, in this project's own graph, used by nothing. The accuracy micro-suite gained `c11_local_import`, whose second function calls
  the same bare name without importing it, so the cheap way to win this recall registers as a precision
  loss rather than a better score; suite recall over all true edges: fast 57.1% → **64.7%**, deep 60.0% →
  **66.7%**, precision unchanged at 100%. **Cost:** no extra parse (the behavioral pass already holds the
  AST) and the same indented-import gate as R1-C29, now shared between the two passes instead of written
  twice — **3.3% of the behavioral pass** on bquant, 4.1% on codemap. Still not resolved on fast:
  `import pkg.leaf` followed by `pkg.leaf.other()` (an attribute chain, not a name — a pre-existing limit
  of the fast resolver at module level too) and a function-local `import *`.

- **A function-local import was invisible, and the report called that "acyclic"** (R1-C29,
  [#11](https://github.com/kogriv/codemap/issues/11)). The import map was built from module-level
  imports only — a limitation recorded about the *extractor* and never traced to the *consumers*, who
  turned it into `_none — import graph is acyclic._`, a property claim over a partial map. The blind
  spot was anti-correlated with the question: a function-local import is precisely what a developer
  writes to break a cycle, so the edges the map could not see were the ones most likely to close one.
  On the benchmark target the report said **1 cycle where there were 41**. Function-local imports are
  now collected by codemap's own AST pass (griffe records neither them nor class-body imports) and
  carried on the edge as `extras.scope`. **A cycle now has two kinds**: `import_cycles` stays the eager
  graph, because "import cycle" means "breaks at import time" and calling a lazy import a cycle would
  report the remedy as the bug; the ones that close only through a lazy import are reported separately
  as coupling you cannot extract your way out of. Class-body imports count as **eager** — they run at
  class-definition time. Everything except cycles — coupling, layers, dependents, orphans — now uses the
  complete map. **Behaviour change worth knowing:** layer violations therefore see lazy imports too, and
  on the dogfood target that immediately surfaced one the report had never shown, reached only through
  an import written inside a function. A gate you can walk around by making the import lazy is not a
  gate. `_none — import graph is acyclic._` is gone from all three renderers that had inherited the
  sentence, enforced by a test that parses codemap's own source rather than asserting on three outputs.
  The tool's 41 cycles are set-identical to an independently computed AST truth set — the acceptance
  criterion, because a matching count is not a matching answer. **Cost:** griffe discards its own AST, so
  this means a second parse per module; the first implementation parsed nearly every file and walked each
  function's subtree separately, which cost ~30% of the fast build before it was caught. With one
  pre-order descent and a gate on *indented* imports (a module-level import is never indented), the
  measured price is **+0.33 s on the structural pass** — 2.02 → 2.35 s median of 7 runs on a 90-module
  package.

- **A result limit was partiality nobody declared** (R1-C28). `search "zone"` returned **50 matches of
  1 259** under an envelope that read, in full, `{"ok": true}` — in the one op whose whole job is to tell
  an agent what exists. Found by measuring a competitor and then asking the same question of ourselves:
  its `callers` defaults to `--limit 20` and says nothing either, which made a 79-entry answer read as a
  20-entry one of a different shape and nearly published a false finding
  ([#1639](https://github.com/colbymchenry/codegraph/issues/1639) upstream; the near-miss is written up in
  [`gaps/limit_truncation_2026-08-28.md`](gaps/limit_truncation_2026-08-28.md)). Every op that accepts a
  limit now carries `limit {applied, returned, total, truncated}` in its envelope — **always**, including
  `truncated: false`, because an only-on-truncation field forces a machine consumer to distinguish
  "nothing was cut" from "this build does not report cuts", and it cannot. `search` counts the full match
  set before slicing, so `total` is the real total rather than the page size. `total: null` is a legitimate
  answer and never an omission: `semantic`'s limit is applied inside the external adapter, so a full page
  comes back with the pre-limit total honestly unobserved. Orthogonal to `epistemic` — an answer can be
  resolution-partial *and* limit-truncated, and collapsing the two would lose which one bit. Ops bounded by
  something that is not a slice of a computed list (`pack`'s token budget, `impact`/`flows` depth) are
  exempt **in writing**, with reasons, and a guard test reads the ops' own source so a new op cannot learn
  a limit without declaring it. The MCP transport's separate `shown`/`total` dialect is folded into the
  same block. Surfaces: `search`, `semantic`, `tests`, `covers`, MCP `impact`/`call_contract`, plus a CLI
  footer on truncation. No schema change. See [`docs/accuracy.md`](docs/accuracy.md) §(c).

### Added

- **The rebuild debounce adapts to how big the change is** (M3.2-f1). A flat 2 s window taxed the common
  case — one file saved — for the burst that rarely happens. A change of at most two files (one save, or a
  module and its test) now settles on 0.3 s; a `git checkout` still coalesces on the full window. The size
  comes from `diff_scopes`, the build's own comparison, so there is no second notion of "how much changed",
  and an unknown size gets the **full** window: the fast path is taken only when the change is *known* to be
  small. Taken from the peer measured in `research/tools/codegraph.md`, which is why its save→answerable was
  0.33 s rather than the 2 s its headline debounce implies. No end-to-end number is claimed here — on the
  machine available, whole-build timings vary by ±30% run to run, wider than the effect; what is pinned is
  the deterministic behaviour, in `tests/test_m32_watch.py`.
- **The graph keeps itself current while you work** (M3.2 — the fourth and last brick). `codemap watch
  ./pkg -o graph.json` rebuilds incrementally once the tree settles; `codemap serve --graph graph.json
  --watch` reloads the warm session when the artifact moves. Measured save-to-answerable at the defaults:
  **8.1–8.7 s** on a real 90-file package, of which **4.3 s** is the rebuild itself — on anything real the
  rebuild dominates, not the polling; on a toy tree it is ~4–5 s, almost all debounce (1.11 s at
  `--interval 0.3 --debounce 0.3`). For scale, the peer that prompted this ships the same loop at
  **0.33 s** save→answerable, measured the same way. Deliberately two commands rather than one: extraction
  inside the resident server would compete with the queries it exists to answer, and a crashing rebuild
  would take the server down with it — so either half also runs alone, and `serve --watch` follows any
  external rebuild, including one typed by hand. What counts as a change is `scope_id`, the same
  content-hash manifest a build records in its sidecar, so the watcher and the build cannot drift apart and
  `touch` is not a rebuild. Polling, not inotify — native events would mean a dependency; the price is named
  and measured rather than hidden (median **50 ms** per poll for a 292-file, 4.7 MB tree, ~5% of a core at
  the 1 s default). A watcher started over a graph that already lags the tree catches up immediately, and an
  unreadable sidecar counts as stale, because "I cannot tell" must not resolve to "it is fine". A syntax
  error rebuilds like anything else — the module's symbols drop out and the diagnostic says *missing, not
  absent*; withholding the rebuild would serve a symbol table for source that no longer exists. A reload
  that catches a half-written file is retried rather than recorded as done, so the server never quietly
  answers from the old graph while believing it is current. See
  [`docs/incremental.md`](docs/incremental.md).

## [0.0.3] - 2026-08-27

**The first published release.** `pip install codmap` — the distribution name, because `codemap` was
taken on PyPI; the command, the import and this repository stay `codemap`. Everything below had
accumulated unreleased since 0.0.2, and the milestone that made publishing possible (M20) was mostly
about discovering that the things this repository claimed about itself were not checked by anything —
starting with the supported Python range, which turned out to be wrong.

### Fixed

- **CI stopped being green on a tenth less than it appeared to cover** (M20). Its second run reported
  474 passed / 55 skipped against 528 / 2 locally: fifty-three of those skips were the dogfood tests,
  which analyse a real external package expected beside the checkout that a fresh runner does not have.
  A green run made of skips — in the milestone that had just written exactly that sentence about another
  job. The target is now checked out and **pinned to a commit**, since its API is what those assertions
  encode and following its HEAD would be a moving input; the job fails if the tests skip regardless.
  Alongside it, `test_resolve_adapter_mode_skips_router` contradicted its own module's docstring ("no
  external tool is needed") by requiring the `ccc` binary on `PATH` — it passed on a machine that
  happened to have it and failed the first time it ran anywhere else. Availability is stubbed; the rule
  under test is dispatch, not installation.
- **The suite runs under plain `pytest`, not only `python -m pytest`** (M20). Four test modules do
  `from tests.frozen import frozen`, which needs the repo root on `sys.path` — `python -m pytest` puts
  it there, the `pytest` console script does not. So the suite passed the way CONTRIBUTING documents it
  and failed the way most people type it, with four collection errors. `pythonpath = ["."]` in
  `[tool.pytest.ini_options]` makes both work. Found by CI on its first run, which is roughly the whole
  argument for having it: an unchecked claim diverges from reality exactly where nobody tried it.
- **A typo in `codemap.toml` no longer paints the CI gate green** (R1-C27). Three loaders — the
  architecture contract, the integration gate, the dead-code whitelist — collapsed `OSError`,
  `ValueError` and `ModuleNotFoundError` into one silent empty result, which every caller then
  rendered as *the user configured nothing*. `tomllib.TOMLDecodeError` subclasses `ValueError`, so
  **deleting a single `]`** from a contract that reported 14 layer violations turned `codemap check`
  into "_No `[architecture]` contract found — nothing to enforce_", **exit 0**. As a CI gate, that is
  a green build on a gate that never ran. The tolerance is unchanged — nothing raises, a bad file
  still breaks no build — but the three conditions are now distinct (`codemap/tomlio.py`), the reason
  reaches every surface that renders a conclusion, and `check` **exits 2** on a contract it could not
  read. Exit 2 rather than a new code on purpose: the status answers *may the pipeline proceed?*, and
  a third code would sort an unreadable contract into the success branch of every `if rc == 2` that
  already exists. The JSON surface carried the same lie (`"ok": true` with zero violations) and is
  fixed in the same place. Found not by dogfooding but by measuring release-readiness; seventh
  application of "`unknown` is never rendered as `none`", and the first aimed at codemap's own
  configuration rather than at a target's source. No schema change.
- **Flat module layouts no longer defeat the build** (R1-C21; issues
  [#4](https://github.com/kogriv/codemap/issues/4), [#5](https://github.com/kogriv/codemap/issues/5)) —
  found within twenty minutes of pointing codemap at a second real target. A directory of sibling modules
  importing each other by bare name used to either **crash** (no `__init__.py`: griffe reports a namespace
  package whose `filepath` is a `list`, fed straight to `Path()` by five separate consumers) or, with an
  `__init__.py`, **succeed with zero `imports` edges** — after which `architecture` reported "no layer
  violations / acyclic" and `dead-code` called every live module an orphan. Sibling imports now resolve,
  labelled `extras.resolution="flat"` because the layout is an inference about `sys.path` rather than
  something the source states; call resolution and attribute access read the same qualified import map.
  A correctly-laid-out package is untouched: `bquant`'s graph is **byte-identical** before and after, and
  the inference is asserted to fire zero times there. No schema change.
  See [docs/flat-layout.md](docs/flat-layout.md).
- **…and across the root boundary** (R1-C21-f1; issue
  [#6](https://github.com/kogriv/codemap/issues/6)) — a consumer root (`--consumer tests`) writing the
  *same* bare-name import produced no edge at all, so `impact` still answered "isolated" for every symbol
  on a flat repo. Consumer-root imports are now qualified the same way, **gated on the core actually being
  flat**: a properly packaged core is never on `sys.path`, so a bare `import config` in a script cannot be
  reaching `pkg/config.py` and no edge is invented (the gate reads evidence — a namespace root, or existing
  `flat` edges — not the presence of `__init__.py`). bquant's full repo-scoped graph is byte-identical.

### Changed

- **`requires-python` is now `>=3.11`, and it is measured** (M20). It said `>=3.10` and had never been
  checked, because there had never been a second interpreter. Running the suite across the full declared
  range found 3.10 failing **13** tests and 3.11 failing **4**, against 512 passing on 3.12/3.13/3.14. Nine
  of 3.10's thirteen were the `tomllib` defect above; the other four (and all of 3.11's) were a fixture
  written in 3.12 syntax — where two of them were failing *because* the tool was right, naming the
  unparseable file with a reason. 3.10 is not bought back with a `tomli` dependency: codemap has exactly
  three runtime dependencies, and spending one on an interpreter whose upstream support ends in October 2026
  is rent on a version nobody is on. Also documented: **codemap parses a target with the `ast` of the
  interpreter it runs on**, so syntax newer than that interpreter is an unreadable input — always named,
  never dropped ([docs/hard-python.md](docs/hard-python.md)).
- **The distribution is now `codmap`; the command, the import and the repository stay `codemap`** (M20/D7).
  `codemap` is taken on PyPI. Only the packaging name moves, so nothing you type changes: `pip install
  codmap`, then `codemap build ./yourpkg` and `import codemap` exactly as before — stated in README's first
  install line rather than left to be discovered. The rename had one non-obvious consequence, and it was a
  provenance one: `provenance.py` looked up its own version with `version(TOOL_NAME)`, which after a rename
  raises `PackageNotFoundError` — turned into `None` by the existing handler, so **the version would have
  vanished from every graph in silence**, making two graphs built by different releases indistinguishable
  again. That is the gap R1-C25 exists to close, reopened by a packaging change. `TOOL_NAME` (the identity
  written into every graph, which does not move) and `DIST_NAME` (what `importlib.metadata` is asked about)
  are now separate, with tests holding both the resolution and the match to `pyproject.toml`.
- **Package metadata is no longer nearly empty** (M20). The wheel now carries a `License-Expression: MIT`
  (machine-readably it declared *no licence at all*, despite shipping an MIT `LICENSE`), project URLs,
  classifiers, keywords and an author. README's **Install** section showed only `pip install -e .` — an
  instruction to clone — and now tells a reader who has not cloned anything how to install, including the
  plain fact that codemap is not on PyPI yet.

### Added

- **CI** (M20) — [`.github/workflows/ci.yml`](.github/workflows/ci.yml), under one rule: *a claim in the
  repository is either checked here or removed*. Four jobs, each defending a sentence a user can read:
  `tests` (matrix 3.11–3.14) holds the test count and the supported range; `determinism` holds README's
  headline property by building the same tree twice and comparing bytes; `wheel` holds that the shipped
  artifact installs and runs, from a directory containing no codemap source — a path never once executed
  before, including the no-checkout branch of `provenance.tool` (R1-C25), which turned out to be correct;
  `interop` installs `readtags` and the `scip` CLI and **fails if they are absent**, because those two tests
  had skipped in every run this project has ever made and a green run made of skips is not a pass.
  Deliberately scoped: `determinism` runs the **fast tier only** — R1-C9 measured that the deep tier is not
  byte-stable, and asserting otherwise would be exactly the unchecked claim this work exists to end — and
  compares two builds within one job rather than across runs, since the determinism failure that taught this
  project the most was a *moving input*. What CI does not catch is written down too: see
  [docs/ci.md](docs/ci.md).
- **`codemap tests <symbol>` — which tests exercise a symbol** (R1-C24, axis A10), as runnable pytest node
  ids, ending in a `pytest …` line you can paste. Plus `--covers` for the inverse, serve ops `tests`/`covers`
  (29 → 31 ops, 26 → 28 MCP tools), and `Query.tests_for` / `Query.covers`. Needs a repo-scoped graph
  (`--consumer tests --mode full`); anything less says so instead of returning an empty list.
  The direct answer that existed before — `callers` — is empty for **82%** of core symbols, because a test
  calls `extract()` and `extract()` calls two hundred things. This walks backwards and returns the *nearest
  band* of tests, ranked by graph distance and nothing else (name similarity would be a guess about intent).
  **Validated against `coverage.py`, not asserted.** Running the suite with per-test contexts gave a
  precision cliff — median precision 1.00 at 1–3 hops returning 2–8 tests, then **0.67 at four hops
  returning 78** — so the default depth is 3, taken from that table. At the cutoff: **57%** of exercised
  symbols get an answer (deep tier, 43% fast), median precision **1.00**, and **93%** of answers contain at
  least one test coverage.py confirms executes the symbol.
  The other **16% come back `unknown`, never "untested"** — the fifth time this project has had to replace a
  confident nothing with an honest unknown. Its dominant cause is named rather than left mysterious: a method
  called on an object the test constructed resolves to no edge.
  The pytest **fixture seam was measured and deliberately not built**: on a suite that has a conftest (894
  tests, 48% taking a fixture parameter, 68 fixtures), exactly **1 symbol of 1043** is reachable only through
  a fixture. See [docs/test-mapping.md](docs/test-mapping.md).

### Fixed

- **`--deep` was a *downgrade* on a flat layout** (R1-C26; issue
  [#10](https://github.com/kogriv/codemap/issues/10)) — reported after the flat-layout fixes were verified on
  a real target: the import graph came alive (0 → 407 edges) but *"0 of 338 in-core call edges cross a module
  boundary"*. The tiers were **exclusive**: with `--deep` every call went to jedi and the name-based resolver
  was never consulted. Measured on that target: **487 calls / 158 cross-module on fast, 336 / 0 on deep** —
  paying for the better tier and receiving less, which is the one direction of failure a user cannot
  anticipate. The mechanism was not "jedi failed": jedi resolves `from leaf import helper` **correctly**, to
  `leaf.helper`, and the internal test `startswith(pkg + ".")` reads a name without the package prefix as
  external. The same defect R1-C21 fixed for griffe's import map, one layer down, at a boundary nobody had
  taught. It also cost 5 true edges on codemap and 5 on bquant, where nothing is flat.
  Now the jedi boundary applies the same sibling inference, and the two tiers are a **union**: when jedi has
  no usable answer — no answer at all, or an internal name that is not a graph node — the name resolver is
  consulted instead of the call being dropped. When jedi resolves a name *outside* the package that answer
  stands: it is a judgement, not a failure. **`calls(deep) ⊇ calls(fast)`** now holds — fast-only edges
  158 → 0 on the reporter's target (cross-module 0 → **234**), 5 → 0 on codemap, 5 → 1 on bquant, where the
  single remaining difference is deep being *more precise*. Accuracy-bench precision unchanged at 100%.
  See [docs/flat-layout.md](docs/flat-layout.md#the-deep-tier).
- **The conservation check no longer misfires on a repo-scoped graph** (R1-C23-f1) — caught in the first
  hour of using it: `--consumer tests --mode full` reported "137 modules built from 48 input file(s)",
  because `inputs.python_files` counts the extractor's walk of the *core* while the module count included
  consumer roots. It now counts core modules only. A point in the check's own favour: it fired on the first
  live discrepancy it met, which happened to be its own.
- **Robustness on hard Python** (R1-C23, axis B2) — a deliberate probe, one module per awkward construct,
  built cleanly and printed **nothing**. Most of it came through honestly (metaclasses, a `type()`-built
  class recorded as an *attribute* rather than an invented class, PEP 562/695, `match`, `async`,
  `singledispatch`, monkeypatching — and `dead-code high` was empty). Five things did not, all silently:
  - **a directory symlink into its own ancestry** produced **615 modules for 15 real ones**, 2378 nodes for
    58, nested 40 deep — while `codemap scope` on the same tree answered `files: 17`. Symlinks are still
    followed (a symlinked source tree is a legitimate layout), but a directory whose real path was already
    walked is not re-entered, and the skipped duplicate is recorded in `provenance.inputs.aliased_modules`.
  - **a file the extractor could not read simply disappeared** — a syntax error or a non-UTF-8 byte removed
    a module with no message, after which every report answered over a tree codemap had not fully seen. The
    build now names them, and the list travels in `provenance.inputs.skipped` with a reason each.
  - **`from X import *` produced no `imports` edge at all**, so the least explicit dependency in the language
    was invisible to layers, cycles and `check`. It now resolves through the same path as any other import.
  - **quoted and `TYPE_CHECKING` annotations were invisible** — R1-C22 taught the graph that an annotation is
    a reference and it only learned the unquoted form, while the quoted one is the idiom for a type that
    would otherwise be a circular import. Same edge, same `resolution="annotation"` label.
  - **a stub-only `.pyi` module was presented as real code.** Its symbols now carry `extras.stub` and are
    never dead-code candidates: "nothing calls it" says nothing about a symbol with no body.
- **A conservation check over every build** — modules cannot outnumber the files that define them, nor fall
  short of them beyond the files already accounted for as unreadable. Both directions are provably wrong
  states, so there is no threshold to tune; the point is the cause not met yet — it flags the symlink
  explosion without knowing what a symlink is, and would have fired on issue #5.
  Measured across the two tool versions on **frozen** copies (the dogfood target was being edited
  concurrently): bquant **+26 edges, 0 removed**, all of them quoted annotations; codemap **+3, 0 removed**;
  node counts unchanged. See [docs/hard-python.md](docs/hard-python.md).

### Added

- **Build provenance in the graph** (R1-C25; **schema 0.11 → 0.12**) — `graph.json` gains a top-level
  `provenance` block: tool name/version/**commit**, `tier` (`fast`/`deep`), the input `scope_id` (M19.A)
  and the target's VCS commit + dirty flag. The artifact used to have four keys and no answer to *"which
  tool, from what tree?"*. Measured: one frozen source tree built by codemap four commits apart gave **30
  edges vs 38** and **12 vs 7** `high` dead-code verdicts — with **both files declaring
  `codemap_schema: "0.11"`**, correctly, because only open `extras` had changed. Provenance is not schema.
  **Timestamp-free and path-free by construction**: two builds of an unchanged tree stay byte-identical
  *including* the block, and no absolute path can enter it (`build_provenance` raises; a test enforces it),
  so the graph remains safe to attach to a ticket. `tool.commit` is **absent, never guessed**, when codemap
  runs from an installed wheel. `tool.dirty` mirrors what `source` records about the target, and for the same
  reason — two builds from one commit with different working trees are two different tools (learned the hard
  way while measuring R1-C23: a clean worktree and a dirty checkout of the same HEAD reported the identical
  commit). Wall clock, `argv` and `cwd` stay in the `*.meta.json` sidecar — identity travels with the graph,
  the rebuild recipe stays home. See [docs/provenance.md](docs/provenance.md).
- **`codemap_schema` is finally read.** It was written and never checked, so a graph predating an
  extraction change was consumed in silence and answered with the new tool's confidence over the old tool's
  blindness. A mismatch now raises a diagnostic through the shared channel — CLI stderr, `stats`, and the
  three report headers at once. A **warning, never a refusal**: every stored graph predates 0.12, and
  turning an upgrade into an outage is not the honest option. `stats` also stops conflating two facts:
  `schema` is what the **graph** declares, `tool_schema` what the running tool writes.
- **`codemap diff` compares provenance before symbols.** Two graphs built by different tools, tiers or
  scope roots are a before/after of the *tool*, not of the code; the pair is now labelled as not
  comparable, above the verdict. On the evidence pair, `diff`'s "✅ No breaking changes" was true at the API
  level while the two graphs disagreed about which functions were dead — which is exactly how a clean
  verdict gets read as proof.
- **`build --incremental` checks the builder, not only the tree** (found by R1-C25, not designed for it) —
  it used to decide from the source alone: no `.py` changed, return the old graph. After a codemap upgrade
  that returns yesterday's graph built by yesterday's extractor, reporting `mode: unchanged` while doing it.
  It now compares the stored tool identity and tier against the running one and falls back to a **full**
  rebuild (`reason: "builder-changed"`); a graph with no provenance counts as a different builder.
- **The determinism tests now freeze their input** (`tests/frozen.py`). Four of them built the live bquant
  checkout twice and compared bytes — which measures whether anyone edited bquant between the two calls, not
  whether codemap is deterministic. One went red during this milestone for exactly that reason. Same
  discipline as the block above, one level down: freeze the input, or you are measuring the wrong thing.

- **Graph diagnostics** (`codemap/diagnostics.py`) — a build that produces **0 import edges across ≥2
  modules** now says so at build time (stderr), in `stats` (a `diagnostics` list beside `freshness`), and
  at the top of `report architecture` / `dependencies` / `dead-code`, *before* any conclusion drawn from
  the empty graph. A namespace-package target is named as well. Derived, never stored — `graph.json`
  gains no field. This half stands alone: it stays correct for any layout the extractor fails to parse.
- A second check for the dimension the first one missed: **≥1 consumer/doc root supplied but not one
  reference from them reaches the core**. The case that prompted it had 75 import edges — so the
  "empty graph" check stayed quiet — and none of them crossed a root boundary.
- Each check carries its own **severity** (`warning` invalidates the findings below it; `note` states a
  fact and invalidates nothing) and its own consequence sentence, rendered through one shared presenter.
  Fixes issue [#8](https://github.com/kogriv/codemap/issues/8), where the namespace-package *note* was
  captioned with the empty-graph *warning*'s "derived from that empty import graph — unknown, not clean"
  over a report computed from 404 import edges: the mirror of the bug the banners exist to prevent.

- **The `high` dead-code band is trustworthy again** (R1-C22; issue
  [#7](https://github.com/kogriv/codemap/issues/7)) — it graded a private function "no inbound calls,
  references, or decorators" while its name sat two lines below the definition. Measured across two real
  packages (codemap's own included) that was **20 of 51** candidates, from three forms the graph did not
  model: a function used **as a value** (dispatch table, `default=` callback), a call at **module level**
  (import-time statements were never walked), and a call inside a **nested def** (the closure was dropped
  wholesale). All three are modelled now — `references` with `extras.resolution="name"` / `"annotation"`
  (labelled apart: a dispatch table implies the symbol runs, an annotation implies a contract), `calls`
  sourced from the module node, and closure calls attributed to the innermost enclosing definition with
  `extras.via="nested"`. Two of the three were missing **call** edges, so `impact`, `callers` and `flows`
  were reading a call graph with import-time work and closure bodies cut out. The grader is untouched:
  it always demoted on an inbound edge, and now it has them. `high` went 46 → 29 (codemap) and 5 → 2
  (bquant); additions only (bquant +364 edge pairs, 0 removed). No schema change.
  See [docs/dead-code.md](docs/dead-code.md#what-counts-as-a-reference).
- **…and a local variable no longer counts as a reference to the function it shadows** (R1-C22-f1; issue
  [#9](https://github.com/kogriv/codemap/issues/9)) — the mirror of the above. Python binds per scope, so a
  read of a locally-bound name is the local, not a module function of the same name; six binding forms
  (assignment, parameter, `for`, `with ... as`, `except ... as`, a nested `def`) produced false edges and
  hid a dead function in `low`. `global`/`nonlocal` opt back out, module-level rebinding is unaffected, and
  function-local **imports** deliberately do not suppress — an import binds the name to the symbol it
  imports, which is what the edge records. Measured inert on real code: 0 edges suppressed on either package.


## [0.0.2] - 2026-08-23

First internal (unpublished) cut. Extracted into a standalone repository from its incubation home (the
`bquant` monorepo), preserving the full M0–M16 development history; since extraction it has grown the MCP
adapter (M17), graph freshness (M18), the input scope manifest (M19.A), SCIP + ctags export (R1-C1/C2),
complexity metrics (R1-C4), relevance ranking + context pack (R1-C6), the closed edge vocabulary (R1-C7),
graded dead-code (R1-C8), the external-tool router/adapter layer (R1-C16), **attribute-access edges
(R1-C20)** and **incremental rebuild (R1-C9)**. Graph schema **0.11**; **363 tests** (+ optional
SCIP/ctags CLI checks when those binaries are present); warm serve surface (23 ops), an MCP adapter, and
SCIP/ctags export. Not published to PyPI (the name `codemap` is taken there — see release notes).

### Milestones

- **R1-C20 — attribute-access edges** (schema **0.11**): closes the issue #1 honesty gap — `impact` on a
  class field returned `refs: []` / `risk: "none"` even with real read/write sites, because attribute nodes
  had no inbound edges. A new closed-vocabulary `accesses` edge (function → the attribute it reads/writes,
  `extras.access`/`resolution`) is emitted by `extract/attrflow.py`: `self.field` / `ClassName.field` /
  construction kwargs on the fast `ast` tier, `obj.field` on a typed local via jedi receiver-type inference
  on the deep tier; unresolved sites are honest counters, never edges to nothing. `accesses` joins
  `_IMPACT_EDGES` (attribute-scoped — columns stay out), so a field's blast-radius is real; `Query.readers`/
  `writers`, a serve `accessors` op + MCP tool, an `attributes` block in the dossier, CLI render. Honesty
  fix: a field with no modelled accessor reports `risk: "unknown"` (+reason), never `none`. On bquant: 1619
  fast + 158 deep `accesses` edges; `impact` on `SwingThresholds.zigzag_deviation` → 6 refs (was `[]`).
  +15 tests. Docs: [docs/attribute-edges.md](docs/attribute-edges.md). Closes #1.

- **R1-C9 — incremental rebuild** (no graph schema change): `codemap build --incremental` recomputes only
  changed modules and splices the rest from the previous graph. The cheap, tier-independent passes (griffe +
  structure + dispatch + family + dataflow, ~4s) run whole and fresh every time; the two expensive jedi
  passes run only on the *affected* modules (changed/added/removed + fresh importers + old dependents), which
  is where ~93s of a ~97s deep build lives. Reuses the `.meta.json` scope sidecar (M19.A) for content-hash
  change detection; falls back to a full rebuild past 50% affected. On bquant a one-file deep edit rebuilds
  in ~5s vs ~60s (~12×). Fast tier is byte-identical to a full build; the deep tier matches a full build up
  to jedi's own run-to-run inference variance (two full `--deep` builds already differ by a few deep edges —
  a documented property of the deep tier, not the splice). `model.to_dict` now orders edges by full content
  so a spliced build serializes identically. +12 tests. Docs: [docs/incremental.md](docs/incremental.md).

- **Fixes:** stale dogfood tests repointed after bquant removed `MACDZoneAnalyzer` (deprecation-detection now
  pinned on a dedicated fixture; blast-radius on `ZoneInfo`); gitnexus router disclaimer test made
  environment-independent (mock `which`). Closes #2.

- **R1-C6 — relevance ranking + token-budgeted context pack** (no graph schema change): codemap becomes a
  first-class context provider. `Query.rank(seeds, root)` scores symbols by **personalized PageRank** over
  usage edges (calls/imports/references/inherits/implements) — global importance with no seeds (hubs like
  `logging_config`/`config` rank top on bquant), or relevance to a context with seeds (symbol id / short name
  / file path; aider's repo-map trick). The PageRank is a **pure-Python power iteration** — no numpy/scipy
  dependency (codemap stays lightweight) — and deterministic. `codemap pack --budget N [--seed X]`
  (`serve/pack.py`, serve op + MCP `pack` tool) renders the highest-ranked symbols into a token budget
  (~4 chars/token estimate, no tokenizer): output never exceeds the budget and top hubs land before leaves;
  seeding on `analyze_zones` surfaces the zone subsystem instead of the global hubs. +12 tests. Docs:
  [docs/pack.md](docs/pack.md). Closes the last open Tier-2 R1-C capability.

- **R1-C7 — closed edge-type vocabulary** (no graph schema change): `model.EDGE_TYPES` declares the closed
  set of 10 edge types (`contains`/`imports`/`export`/`inherits`/`decorated_by`/`calls`/`references`/
  `implements`/`reads`/`writes`), each documented; node `kind` stays an open set by design (edges are typed,
  nodes aren't). `tests/test_r1c7_edge_vocab.py` pins the set and fails if a real graph emits an undeclared
  type (a new relationship must be added to the vocabulary, not emitted silently) or if a declared type stops
  appearing (no dead vocabulary). Caught and fixed a drift in passing: both `model.py` and DESIGN §2 wrote
  `exports` while the code emits `export`. +3 tests.

- **R1-C8 — dead-code confidence + whitelist** (no graph schema change): `report dead-code` now **grades**
  each uncalled-private-function candidate instead of listing flat — **high** (no inbound edge or hook),
  **medium** (a decorator / registry may invoke it implicitly), **low** (something *references* it → likely
  alive) — each with a provenance reason naming why. The **low** tier is the false-positive cut a call-only
  tool (vulture) can't make: codemap's cross-root reference edges show a private helper is used by a test, a
  re-export, or a registration. A `[dead_code].whitelist` (exact id / `fnmatch` glob) in `codemap.toml`
  suppresses framework-wired candidates (argparse `set_defaults`, dispatch dicts), and `--min-confidence`
  filters by tier. `Query.dead_code(...)` is the core; `dead_symbols()` stays a back-compat wrapper. Surfaces:
  CLI `report dead-code --min-confidence`, serve/MCP `report` op. +10 tests. Docs: [docs/dead-code.md](docs/dead-code.md).

- **R1-C16 — external-tool router/adapter layer** (no graph schema change): codemap can call a
  **user-installed** external tool for capabilities outside its scope — opt-in, off by default, bundling
  nothing (calling ≠ distributing). Two modes on a license gradient: **router** (forward the answer as-is;
  any license) and **adapter** (translate the output into codemap's own contract; permissive/MIT-Apache
  only, machine-enforced at registration). The router half shipped earlier (GitNexus passthrough,
  `codemap route`); this adds the **adapter** half and the flagship use: **semantic search enriched to
  codemap symbols**. `codemap semantic "<query>"` (also the `semantic_search` MCP tool + serve op) routes a
  concept query to an opt-in **cocoindex** adapter (Apache-2.0, local, no DB/key), then resolves each fuzzy
  hit `(file, line)` to the **exact codemap symbol** at that location via the graph — fuzzy retrieval, exact
  structure, the composition neither tool gives alone. Unresolvable hits are kept honestly as `unresolved`;
  hits de-dup per symbol (best score). Enrichment lives in `serve` (needs the query layer); the adapter
  stays graph-free so `integrations` remains a near-leaf layer (codemap's own architecture contract enforces
  this — dogfood stays green). Generalized: any permissive retrieval tool registers the same way. Core works
  with no tool installed (→ empty result, never an error). +12 tests. Docs: [docs/integrations.md](docs/integrations.md).

- **M19.A — input scope manifest** (no `graph.json` schema change): codemap is deterministic on its output;
  this adds the symmetric thing for its **input**. `codemap/scope.py` resolves a scope (build args) to a
  sorted file list, content-hashes each (sha-256), builds a **profile** (files/bytes/loc by role & ext +
  largest), and computes a **`scope_id`** — same id ⇒ provably identical input. Operates **in place** over
  the real tree (the live path); **git-mode enumeration** (`git ls-files`, preferred when available) yields
  the gitignore-correct set for free — the `venv_bquant` trap from the graphlens pilot is impossible by
  construction — and records git provenance (`commit/ref/dirty` + free `git_blob`), while identity stays
  sha-256 (mode- and dirty-independent). New CLI `codemap scope <path> […] [--no-git] [--json]` and
  `codemap scope --diff A.meta.json B.meta.json`; `build` writes the `scope` block into the M18 sidecar.
  Stdlib-only (hashlib/subprocess). Substrate for R1-C9 (Merkle incremental) and M3.2 (hash-freshness).
  +7 tests. Design: [docs/design/scope.md](docs/design/scope.md).
- **R1-C1 — SCIP export** (no schema change): `codemap export scip -o index.scip` emits a
  [SCIP](https://scip-code.org/) index so Sourcegraph, Glean and any SCIP consumer light up
  go-to-definition, symbol search and type hierarchy over codemap's graph. Highest-value interop move
  from the R1 landscape. **Honest scope:** codemap's graph is symbol-level (no call-site coordinates),
  so the export is *definitions + SymbolInformation* — one Definition occurrence per located node, kind,
  docstring, and `inherits`/`implements` as SCIP `relationships` (`is_implementation`); reference
  occurrences (find-references) are deliberately omitted rather than faked. Symbol strings are built from
  codemap's canonical ids via the SCIP descriptor grammar (namespace `/`, type `#`, method `().`, term `.`).
  `protobuf` is an **optional** extra (`pip install codemap[scip]`); vendored bindings generated from the
  official `scip.proto`, lazy-imported. Deterministic bytes; validated by protobuf round-trip and the real
  `scip print` CLI. Partially satisfies R1-C7 (structured descriptor ids). +8 tests.
- **R1-C2 — ctags export** (no schema change): `codemap export ctags -o tags` emits a universal-ctags
  `tags` file — the lowest common denominator of editor navigation (vim/Emacs/`readtags` binary-search a
  sorted tags file). `codemap/serve/ctags.py` renders one extended-format line per **definition**
  (class/function/method/attribute): a `/^…$/` search-pattern address when the source line is readable
  (robust to line drift; `\`/`/`/`$` escaped), else a bare line-number address (always available from the
  graph). Extension fields are all facts codemap already holds — `kind` (c/f/m/v), `line:`, `scope`
  (`class:Foo`; module scope omitted as universal-ctags does), `signature:(…)` + `typeref:typename:…` for
  functions, `access:` (public/private), `end:`. **Honest scope:** definitions only (no reference tags —
  that is SCIP's job); modules are files not tags (skipped); re-export aliases (a symbol with no own
  location) are skipped so each definition is tagged once at its real site. Deterministic: pseudo-tags
  declare `!_TAG_FILE_SORTED\t1` and real tags sort by name→file→address (binary-searchable). Stdlib-only.
  On bquant: 1585 tags, byte-stable. +9 tests (`readtags`-CLI check when present). Docs:
  [docs/export.md](docs/export.md).
- **R1-C4 — per-function complexity metrics** (schema **0.10**): function nodes carry
  `extras.complexity` = `cc` (McCabe cyclomatic), `volume` (Halstead), `sloc` (physical span) and
  `mi` (Maintainability Index, 0–100). Computed in the behavioural AST pass (same walk as the control
  skeleton) — **source-only, stdlib-only (no radon), deterministic**; cyclomatic counts decision points
  over the function's *own* body (nested defs are separate nodes, not double-counted). codemap's value
  isn't the metrics (radon has those) but **blending them with the graph's structural signals**:
  `Query.hotspots` annotates god-classes with `total_cc`/`max_cc` and adds a `complex_functions` list
  (top by cyclomatic, `min_cc` threshold); `report architecture` and `report behavior` render them; the
  `query` dossier carries per-symbol cc/mi/volume/sloc. This separates "big by connectivity" from "complex
  by McCabe" — e.g. on bquant `NotebookSimulator` (23 methods, ΣCC 50) vs `StatisticalPlots` (23, ΣCC 111).
  +15 tests. Closes the last open Tier-1 R1-C capability.
- **R1 — research track opened** (docs only): survey of adjacent code-analysis / code-graph tools in
  `research/` — a landscape map (comparison matrix + integrate/wrap/learn verdicts) plus four theme reports
  (AI-context/repo-map, code-graph/index infra, query/dataflow engines, Python graph/arch peers). Grounded,
  web-verified. Net finding: the field is converging on codemap's thesis (source-only, deterministic,
  precise graph, no stale index); differentiators are the canonical diffable `graph.json` with provenance
  and native agent/MCP verbs. Concrete capability candidates (SCIP/ctags export, architecture-contracts
  `--check`, complexity metrics, relevance ranking + token-budgeted pack, …) logged as use-driven backlog
  items (R1-C1…C15, fully specified with scope/acceptance/effort, tiered by value÷cost) — including a
  bottom-up field intake (R1.5) of curated Telegram sources that confirms the field has converged on
  codemap's thesis and adds the live competitor roster + a grep-vs-graph benchmark. No code/schema change.
- **F23 — impact accepts a full/canonical id** (no schema change): `impact` (op, markdown, CLI) resolved
  its input by short name only, so passing a full id like `pkg.mod.Class` — exactly what `query`/`search`
  return — matched nothing and gave a falsely-empty blast radius (found on a live task). Added
  `Query.impact_targets` (node-id → itself, short name → all matches, else canonical/where_defined) and
  routed both `_op_impact` and `render_impact` through it. The extraction was fine — class instantiation
  was always captured; the bug was serve-layer input resolution.
- **M18 — graph freshness** (no schema change): the MCP server serves a static graph, so `stats` now
  reports `freshness` (`built_at` / `age_seconds` from the file mtime) — an agent can tell the map may be
  stale. The canonical graph.json stays timestamp-free (determinism preserved); build recipe + time live
  in a sidecar `<graph>.meta.json`, and `codemap refresh <graph.json>` rebuilds from it. First step of the
  deferred freshness work (M3.2), prompted by the now-live MCP consumer.
- **F22 — compact MCP payloads** (no schema change): shaped from the first live agent-over-MCP run.
  The `impact` and `call_contract` MCP tools are compact by default — `impact` omits the duplicate
  markdown and caps the flat ref list at `limit` (by_root counts stay complete); `call_contract` caps
  its list. `full=true` returns everything. On a hub (`MACDZoneAnalyzer`) this cut the `impact` payload
  ~65% and `call_contract` ~49%. Underlying ops / CLI unchanged (markdown still rendered there).
- **M17 — MCP adapter** (no schema change): `codemap serve --mcp` exposes the warm serve surface as
  Model Context Protocol tools (18 tools, one per agent-facing op) so an AI-agent host can drive
  codemap natively. Thin wrapper over `Session.handle` — the ambiguity signal (`resolved.ambiguous`)
  and error envelopes pass through unchanged. `mcp` is an **optional** dependency
  (`pip install codemap[mcp]`); the import is lazy so codemap works without it.
- **M16 — architecture overview** (schema 0.9): `report architecture` — layers + direction/violations
  (order-free), coupling (Ca/Ce/instability), god-objects & call-hubs (pervasive-tagged); `Query.layers/
  coupling/hotspots`, serve op `architecture`.
- **M15 — diff / change-review** (no schema change): `codemap review <diff>` → risk-sorted change-set
  dossier; `Query.symbol_at`/`symbols_in_range` (location→symbol), serve ops `locate`/`review`.
- **M14 — soundness** (schema 0.9): `canonical_info` surfaces ambiguity (`resolved.ambiguous`) instead of
  silently picking one of many defs; dataflow access-form (`subscripted` / `access`) so `columns()`
  returns real column-like keys, not dict-literal payload noise.
- **M13 — serve ergonomics** (no schema change): discovery/orientation ops — `search`, `families`,
  `columns_of`, `source`, `resolve`; re-export canonicalization; `file:line` in query results.
- **M3.1 — warm serve**: resident process, graph in memory, line-delimited JSON over stdio,
  transport-neutral (MCP-mappable).
- **M8–M12** (schema 0.5→0.8): provenance-aware dead-code, registry-family `implements` links,
  class-chunk call aggregation, call-site argument contracts, string-key column dataflow.
- **M6–M7**: repo-scope / impact (multi-root provenance); registry-aware call bridging.
- **M0–M5**: canonical graph (structure, imports, exports, inherits), query API, behavioral call graph,
  deep call resolution (jedi), and the RAG/vault/mermaid render views.

See [BACKLOG.md](BACKLOG.md) for the detailed milestone log and [gaps/](gaps/) for the dogfood runs that
drove each one.
