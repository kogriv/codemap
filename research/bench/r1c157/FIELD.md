# R1-C157 — field check for 0.0.57

Plan recorded 2026-12-12 before inspecting the request counts. The
[synthetic acceptance](README.md) remains the compatibility and safety
test. This separate observation asks whether the proposed report is
useful on a real Codex workspace.

## Protocol

- Freeze the existing Codemap conversation before this check. Use only
  the log that started in this checkout. Keep raw data and all parsing
  of real wrapper text on the original host. Never run transcript code.
  Publish aggregate counts only. No account data, paths, request IDs,
  prompts, tool arguments, transcript excerpts or per-event records.
- Compare the candidate CLI with an independent census for the last
  1, 7 and 30 days. These are overlapping windows of one conversation.
  Inspect project scope, timestamps, IDs, direct requests and wrappers.
  Check the same input against a sibling root. Confirm that duplicating
  requests cannot increase the measured totals.
- Use a JavaScript parser to check plain literal tool calls independently
  of the reader's lexical scan. Count each wrapper at most once per
  category. Track parse failures, dynamic lookups and shell wrappers
  separately. A syntax tree cannot prove execution. Investigate differences
  without exporting the input. Check both JSON and Markdown.
- On m99 use generated JSONL only. Compare small inputs and a large
  mixed directory with identical eligible calls. Check totals, elapsed
  time and peak memory in a single CPU slot. Report the machine and
  workload limits of this measurement.

## Decision

Require direct counts and the fraction to agree with the census. An
empty denominator must stay undefined. Investigate any cross-project
counts, duplicate inflation, private output, unexplained wrapper mismatches
or failures on valid requests before recommending release. Distinguish a
correct report with limited visibility from an estimate of actual usage.
Do not extrapolate from this project to other users. Treat scan cost
as a separate operational finding.

## Result on 2026-12-12

**Recommend 0.0.57 for reporting direct requests and possible MCP calls
inside wrappers.** In this conversation the direct share was undefined
in every window. The report cannot estimate overall Codemap adoption from
these logs. Keep the explicit source selection and the distinction between
a missing denominator and a measured zero. The release wheel still needs
its own installation and CLI checks.

The candidate was the same working tree as the synthetic check on
`f2b2aa6`. SHA-256 checks matched the tested CLI and both usage readers.
The installed release 0.0.56 does not implement `--source codex`.

### One project, one conversation

Only one log started in this checkout. We froze it before the field
probes and limited local processing to a single low-priority CPU. A
temporary memory-backed copy was removed after the check. The 30-day
report on the complete frozen log matched the report on its context
and tool request records alone. Shorter windows used that projection.
No request crossed a window boundary during the comparison.

| Days | Unique requests | Exec wrappers | Literal MCP candidates | Prefix only | Direct MCP / CLI / grep | Share |
| ---: | ---: | ---: | ---: | ---: | --- | --- |
| 1 | 469 | 469 | 20 | 9 | 0 / 0 / 0 | Undefined |
| 7 | 716 | 713 | 24 | 10 | 0 / 0 / 0 | Undefined |
| 30 | 2,027 | 1,884 | 59 | 26 | 0 / 0 / 0 | Undefined |

The windows overlap. The longest covers the available history from
November 24 through December 12. All 83 context records belonged to
the project. The independent census found no direct Codemap or shell
requests. Of 2,027 distinct requests, 143 were other function calls.
A sibling project selected zero requests. Reading a second copy of the
projected stream skipped 2,027 duplicates and left the totals unchanged.
The original stream had no malformed, duplicate or unscoped requests.
JSON matched an allowlist of expected fields and values, including the
user-supplied root. Markdown matched the rendering of those same values.
No prompt, transcript file name, ID, command or argument was needed to
reconstruct the reports. Nonzero direct counts remain covered by U3.

### Independent check of wrappers

Acorn 8.18.0 parsed all 1,884 wrapper bodies as JavaScript without
executing them. For each wrapper, inspect call expressions whose callee
is a member of the identifier `tools`. Accept an ordinary member name,
a literal string key or a template key without substitutions that starts
with `mcp__codemap__`. Compare that flag with the lexical match for the
same wrapper. There were zero disagreements. The CLI totals also matched
the parser counts in each window. Of the 85 wrappers containing the
prefix, 26 had no literal call. Two of those included dynamic member
lookups. Their targets remain unknown.

### What a shell wrapper can hide

This exploratory count is separate from the CLI output. Use the same
syntax trees to find literal shell tool calls. Keep an unambiguous
command property in an object literal with no spreads or computed keys.
Only string literals and templates without substitutions qualify. Feed
the text to the candidate's existing shell classifier. Count each wrapper
once per category. This checks coverage, not the classifier's accuracy.

| Days | Shell wrappers | With a static command | Possible Codemap CLI | Possible grep/rg | Both |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 44 | 40 | 0 | 17 | 0 |
| 7 | 230 | 221 | 0 | 62 | 0 |
| 30 | 1,134 | 1,025 | 17 | 254 | 5 |

At least one command could be classified in 1,025 wrappers. Of the
1,134 shell wrappers, 116 included an unresolved command, including
seven with a mix of literal and unresolved commands. The 266 wrappers
with either CLI or grep candidates could include unexecuted branches.
Helper functions and dynamically built commands can hide additional
calls. Never combine these counts with the direct numerator or denominator.
An optional separate shell candidate breakdown merits further evaluation.

### Cost of scanning unrelated records

On m99, one CPU, Python 3.12.16, each measurement launched a fresh
candidate CLI with `--days 7 --format json`. The selected file contained
one direct MCP request and a single mixed shell request. An unrelated
128 MiB file had 16,384 records of 8 KiB each, starting with a sibling
context. Every sixteenth remaining record starting with the first was
a recent tool request. The rest were old tool results. The 2 GiB case
used sixteen hard links to this file, giving a warm decoding workload.
This measures logical input processed and excludes cold disk cost.

| Extra logical input | Wall time in seconds | Peak RSS in KiB |
| --- | --- | --- |
| None | 0.338 | 39,860 |
| 128 MiB | 0.751 | 39,704 |
| 2 GiB | 7.330, 7.051, 7.098 | 39,868, 39,860, 39,824 |

All five runs returned one MCP, one CLI and one grep observation,
giving 2/3. Filtering protected counts across scopes. The reader still
decodes unrelated records, even with a short time window. For frequent
checks on a large history, point `--transcripts` at a smaller relevant
directory and keep `--root` explicit. The median 7.098 seconds describes
this synthetic workload only.
