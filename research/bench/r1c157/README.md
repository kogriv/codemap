# R1-C157 — Codex usage acceptance

2026-12-12 · [Gap](../../../gaps/codex_usage_2026-12-12.md) ·
[Design](../../../docs/design/codex_usage.md) ·
[Usage guide](../../../docs/devkit.md#codex-sessions) ·
[Separate field check and release decision](FIELD.md)

The base was `f2b2aa6c50a785e752e3f19eadfe8955d943a4cd`. The control used
the published 0.0.56 wheel with SHA-256
`35a9a4c551dfd2d25c9ced072a52c1e7b24f787106c6ea16240086b4cfd9629e`.
The candidate was an editable checkout with the same package version.
The new switch belongs to the candidate only. All input in this acceptance run was synthetic.
The earlier [R1-C131 observation](../r1c131/TRAFFIC-RESULTS.md) motivated
separate wrapper counters. No personal transcripts were used for acceptance.

## CLI comparison

In disposable directories, run `codemap devkit usage --root "$project"
--transcripts "$logs" --days 2` with and without `--source codex`.
Select `--format json` for counts. The control reported zeros using the
default Claude reader and rejected the explicit Codex switch with exit 2.
The candidate retained the default and produced the following results
when explicitly reading Codex.

| Synthetic input | Observed |
| --- | --- |
| One prefixed MCP request and one namespaced request | 2 MCP |
| A CLI request piped or chained to a search, plus a separate search | 1 CLI and 2 grep |
| The direct observations above | 3/5 in JSON and 60% in Markdown |
| Two literal tool calls in a conditional wrapper, plus a separate wrapper with a quoted name and comment | 1 candidate and 1 mention only, no change to 3/5 |
| Duplicate ID, malformed JSON, file with no context | One diagnostic for each, no additional requests |
| A sibling directory, a request nine days old, a tool output and a message | Excluded |
| Wrappers without direct observations | Null fraction and an em dash in Markdown |

Across empty, CLI-only and mixed Claude input, reports from the default
and explicit Claude readers matched the published output byte for byte
in both formats. No private canary, command text or transcript file name
appeared in either Codex report. The execution marker was absent.

## Reproducible tests

The [eight regression tests](../../../tests/test_r1c157_usage.py) generate
their own records and exercise the parser and CLI. Run them with both
existing suites to include Claude compatibility.

```sh
python -m pytest -q tests/test_r1c157_usage.py tests/test_fast_field_and_usage.py tests/test_r1c108_devkit.py
```

All 43 focused checks passed on m99 with Python 3.12.16. Separate command
line comparisons ran in a one-CPU slot. The share measures direct request
categories. A wrapper-only workflow can use Codemap extensively while
producing no measurable share.

## Full acceptance and impact

The full two-CPU run on m99 passed 1,665 tests in 300.75 s. Three optional
checks skipped because `ccc`, `readtags` and `scip` were absent. The
architecture check with `--require-contract --require-current` passed
all 13 layers and `no_cycles`. The [diff review](review.md) covered 36
changed symbols and the devkit guide. The working MCP reloaded the m99
graph with 4,217 nodes, reported current scope and verified the source
of `usage_codex.count`.

At depth one, the parser still had two core callers and four tests. The
dispatcher called both readers. The Claude counter had four direct test
callers and the Codex counter had three. Both readers use the shared
shell tokenizer. The fast graph cannot identify which renderer a local
variable selects at runtime. Both Markdown paths were exercised through
the CLI, including the Codex renderer with no direct callers in the graph.
