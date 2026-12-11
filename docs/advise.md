# `advise` — what to use where codemap stops

codemap answers structural questions about Python. An agent's next question is often outside that: a
TypeScript call graph, duplicated code, a security pattern, how many queries a view makes. `advise` answers
it from the codemap lab's catalog. The catalog says what codemap covers for each need and which other
tools exist, and for each tool what the lab actually saw. Design and acceptance:
[`design/advise.md`](design/advise.md) (R1-C110).

```bash
codemap advise                          # every need: codemap's coverage and the best other tool
codemap advise "ts call graph"          # one need, by id or free words
codemap advise --root .                 # the languages here, and the needs codemap does not cover for them
codemap advise --lang rust              # the Rust recipe first: per audit axis, what to use and what to avoid
codemap advise --lang go                # verified Go navigation and package-import advice
codemap advise --tool import-linter     # one tool: every claim, the latest release seen, news
codemap advise --news --days 30         # the feed
codemap advise --refresh                # the lab's current catalog from main, no codemap release needed
```

Through MCP: `advise(need, languages, tool, news_days)` returns the same answer as JSON. The server's
instructions tell the agent to call it for questions outside the Python graph.

## Reading a claim

Each claim is about one tool and one need, and carries a status:

| Status | What the lab did |
|---|---|
| `measured` | scored it against the lab's truth for this need; the evidence link opens the card section with the numbers |
| `probed` | ran it on a real tree for this need, without scoring |
| `read` | knows it from its docs or a survey; **nobody here has run it** |
| `rejected` | tried it and found it unusable for this need, with the reason |

Measured on Python says nothing about TypeScript. A tool measured for the Python call graph is `read` for
the TypeScript one until someone runs it there.

Two flags say a claim may be out of date:
- `stale` means it was checked more than `stale_after_days` before the catalog's date;
- `drift` means a release newer than the measured version has come out since.

**Asked about a language** (`--lang`, `--root`, MCP `languages`), `advise` shows only tools whose recorded
languages include it, or that are language-agnostic, and it lists the others as `excluded`. A measurement
counts for the language it ran on: a tool measured on Python shows for Rust as `read`, with the note "measured
on python only", and the other way round. A language named in the question itself ("ts call graph", "rust
blast radius") filters the same way.

Before relying on a `read` or `probed` tool, ask it a question whose answer you know on your own tree.

codemap's own coverage is part of every answer: `covered`, `partial` (with the caveat and its backlog id)
or `none`. A `covered` or `partial` claim names the tests in codemap's suite that prove it.

## Recipes: what to use, per audit axis

For a language the lab has benchmarked, the catalog holds a **recipe**: one row per audit axis (navigation,
dead code, module cycles, layers, change impact, duplication, and the axes the ecosystem's own tools cover),
naming what to use, what a lab tool adds, and what to avoid, each with a reason and the evidence. Native
tools come first; a lab tool appears in `use` only with a measured gain over them, and a tool whose output
misleads on that language is listed under `avoid` with the number that says so.

With a language filter, the overview starts with the recipe table and each need answer with its row (JSON key
`recipe`). Rust was measured on ripgrep against rust-analyzer.
The Go recipe uses gopls for navigation, Go package metadata for imports,
depguard for active-build import policy, and GitNexus for changed symbols and
affected flows. Its policy row records when the tested go-arch-lint configuration
also inspected inactive source. For package impact, the review row uses a
reverse walk over the active imports. A mixed workspace can select a language
explicitly.
See the [Rust measurements](../research/tools/_rust/README.md) (R1-C111, R1-C112)
and the Go measurements for [navigation and imports](../research/tools/_go/RESULTS.md)
and [CI policy and diff review](../research/tools/_go_arch/TOOL_COMPARISON.md).

## The boundary in other answers

A not-found answer whose input names a file codemap does not read (`web/app.ts`, `cmd/main.go::Run`) carries
`outside_graph: {language, advise}`. The file is not in the graph, which does not mean nothing uses it.
`codemap devkit` writes the same rule into the project's agent rules block. That block also names the
languages found outside Python.

## How the catalog stays current

The catalog is `codemap/advise/data/matrix.toml` (reviewed claims) plus `feed.json` (latest releases, news).
Both ship in the package and are published on `main`, and `--refresh` caches the newer copies. The cache holds
them as one generation: both files go into a new `gen-*` directory, then the pointer file `current` is replaced.
An old generation is removed only when `current` does not name it and it is older than ten minutes, so a second
`--refresh` running at the same time, or a reader that has just taken the old path, still finds a whole pair. A
pointer to a missing generation is reported in the catalog's notes (R1-C124, R1-C135). The inventory
page [`research/matrix.md`](../research/matrix.md) is generated from them.

- **Every week** a script reads PyPI, npm and GitHub for every watched tool. It records the latest release and
  flags claims whose tool has moved on (`research/tools/_watch/releases.py`). A routine also scouts for new
  tools and advisories. What it adds arrives as `read` claims and `verified: false` news on a branch for
  review.
- **On drift or staleness**, a claim is re-measured with the card procedure on the lab's frozen tree.
- **codemap's suite guards the data:**
  - every evidence link resolves to a heading in a card;
  - every claim meets its status's requirements;
  - every test codemap cites exists;
  - every card has a tool;
  - the inventory page equals its render.

`advise` installs and runs nothing. It is a lookup over reviewed data, with no model involved.
