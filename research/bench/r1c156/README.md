# R1-C156 — Git post-commit lifetime and graph publication

Linux, 2026-12-12. [Gap](../../../gaps/post_commit_publication_2026-12-12.md)
· [Design and acceptance](../../../docs/design/post_commit_publication.md)
· [Deployment](../../../docs/devkit.md#choosing-how-commits-rebuild-the-graph).

## What failed

The v9 hook started the publisher in Git's process group. Its child build
could continue in a different group if the runner removed the original
group. A successful child exit did not imply that anything moved its
output into place. A missing terminal log entry and an apparently finished
staging graph are consistent with that sequence. The original incident
had no process trace, so the exact historical cause remains unknown.

## Measurements

The [process experiment](reproduce.py) starts each Git commit in a new
session. A real control commit must publish both files and log success.
During the second commit the experiment replaces only the fixture hook's
CLI assignment with a gate. After recording the process identities the
gate runs the same real CLI. The Linux subreaper waits for the fixture's
descendants and checks group ownership before exercising group cleanup.

| Case | Observation |
| --- | --- |
| [Published 0.0.55, v9](results/baseline.json) | Git returned first. The publisher was in Git's group. Removing that group killed the publisher. The build exited 0, staging hashes changed, both live files and the completion log remained identical. |
| [Candidate, v10 default](results/protected.json) | Git returned first. The adopted publisher led its own group. The original group was already empty, so no signal was delivered. The publisher exited 0, both live files changed and the log recorded success. |
| [Candidate, v10 foreground](results/foreground.json) | Git was still waiting at the gate. When the build was released, both files changed and success was logged before completion. |
| [One resident MCP process](results/live.json) | An absent docs root caused exit 2. Live hashes, inodes and mtimes remained unchanged, with zero reloads. The attempted symbol was absent and currency was behind. After a successful commit there was one reload, the added symbol resolved and currency matched the new scope. |

The [live check](live.py) uses MCP STDIO protocol 2025-11-25 and
`serve --watch` with 0.1 s polling and debounce. A zero currency TTL
isolates publication from the normal currency cache. The test restores
the missing docs root before checking currency, leaving the source edit
in place. It uses no manual reload. Checksums describe each run's own
files and can differ across temporary directories and build times.

## Reproduction

Use Python 3.12 on Linux with Git, Bash, GNU coreutils and util-linux
`flock`. Use a separate interpreter for the released wheel and another
for an editable candidate with the MCP extra. Run each command standalone
from this directory. The programs use disposable repositories and synthetic
modules. The default experiment deliberately terminates the fixture's Git
group after the commit has returned.

```sh
"$RELEASE/bin/python" reproduce.py "$RELEASE/bin/codemap"
"$CANDIDATE/bin/python" reproduce.py "$CANDIDATE/bin/codemap" --protected
"$CANDIDATE/bin/python" reproduce.py "$CANDIDATE/bin/codemap" --foreground
"$CANDIDATE/bin/python" live.py "$CANDIDATE/bin/codemap"
```

The release wheel SHA-256 was
`00fea4e7df9e5b6ab975c1c966af272a857753dbd0286b606b5c5ecf9ce0c604`.
The candidate was based on `47a7146a75601336778bf4f05051b721d59d04bb`.
Both reported package version 0.0.55 during development. Devkit version
and executable origin distinguish them. Implementation ran on k99 with
Codex pde. Replays ran on m99 with Python 3.12.16 and one CPU. The 139
focused checks ran with two CPUs and passed, including disabled and invalid
settings, signal handling, writer handoff, publication rollback, the index,
template checks and preservation of foreign hooks.

The complete pytest run on m99 passed 1,657 tests in 389.38 s. Three
optional tests were skipped because `ccc`, `readtags` and `scip` were
absent from PATH. In a separate temporary checkout, the wheel installed
the v9 hook with `--no-build`. After setting the local mode to `off`,
candidate status reported `outdated`. A normal `devkit update` followed
by status showed v10, `current` and `off`. A Git commit with
`CODEMAP_FULL=1` created none of the build, queue, lock or index files.

## H5 — architecture and impact

On m99, `codemap check --graph .codemap/graph.json --root . --require-contract --require-current`
passed for the project graph. The check also passed with this experiment
included as a consumer. Both graphs matched their source trees and passed
the 13-layer contract and `no_cycles`. The [diff review](results/review.md)
used the expanded graph to include both experiment scripts. It identified
52 changed symbols and one documented CLI page. The devkit guide covers
mode selection, migration and the limits of process group isolation.

The working checkout received the standard graph, metadata and devkit
index built on m99. Automatic builds stayed off. The resident MCP reported
4,178 nodes, answer format 13 and `currency.status=current`. The source of
`codemap.devkit.install._hook_mode` was verified. Fresh depth-one impact
queries returned all direct references without truncation.

| Symbol | Core callers | Test callers |
| --- | --- | ---: |
| `install.init` | `cli._devkit_dispatch` | 10 |
| `install.update` | `cli._devkit_dispatch`, `install.init` | 11 |
| `install.status` | `cli._devkit_dispatch` | 7 |
| `hooks.currency_line` | `hooks.brief`, `install.status` | 2 |

Git invokes the shell template outside the Python graph. The real commits
above cover that entry point.
