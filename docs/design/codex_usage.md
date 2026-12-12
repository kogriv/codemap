# R1-C157 — project-scoped Codex usage

[Gap](../../gaps/codex_usage_2026-12-12.md) ·
[Prior measurement](../../research/bench/r1c131/TRAFFIC-RESULTS.md).
Decisions and acceptance criteria recorded before implementation.

## Decisions

1. Keep Claude Code as the default. Add `devkit usage --source codex` and
   explicit `--source claude`. No autodetection or merging. The Codex
   default is `$CODEX_HOME/sessions` with `~/.codex` as the home fallback.
   `--transcripts` overrides the input directory only. Keep the existing
   Claude API, output fields, share and display.
2. Select by the current absolute working directory recorded in each
   stream. A session starts with unknown scope. Read `session_meta` and
   `turn_context` even outside the time window. Accept the project or a
   descendant of `--root`, never a sibling with a common prefix. Clear
   stale scope on invalid context. Compare normalized paths without
   opening paths supplied by the logs. Scope describes the session or
   turn, not each subprocess, worktree alias or shell command.
3. Count timestamped `response_item` requests within the window, once
   per nonempty call identity across the selection. Exclude replies,
   pasted text, malformed requests and records with unknown scope.
   Count direct MCP names and namespaced calls. Classify literal shell
   commands in direct Codex shell requests using the existing simple
   command positions. Each can add one CLI and one grep observation.
   These are requests. Their exit status is unknown.
4. Report `exec` wrappers separately. Count a wrapper containing one or
   more literal Codemap tool calls as one candidate. Separate wrappers
   with mentions only. Ignore quoted strings and comments when matching
   calls. Do not infer results, aliases, dynamically generated names or
   calls made by arbitrary shell code embedded in JavaScript. Never
   evaluate a transcript. Reuse the lessons from R1-C131 without a runtime
   dependency on the research directory.
5. The share uses only direct observations, (MCP + CLI) / (MCP + CLI + grep).
   Display an undefined share when the denominator is zero. Show the
   source, scope, limitations, wrapper counts and basis in JSON and
   Markdown. Emit no arguments, command text, record IDs, transcript
   filenames or arbitrary strings from the logs. Avoid following symlinked
   transcripts. Process input incrementally and handle malformed records.
   No new dependencies, graph changes or MCP protocol changes.

## Acceptance

| ID | Criterion |
| --- | --- |
| U1 | Reproduce 0.0.56 with synthetic Codex records. Compare default and explicit Claude output with the original contract, including CLI-only traffic. |
| U2 | Cover both directory defaults and overrides, sibling and child directories, context changes, missing scope, timestamps and duplicate IDs across files. |
| U3 | Two direct MCP requests, one CLI and two grep observations give 3/5. A mixed command counts in both categories. Messages and results do not count. |
| U4 | A wrapper with two literal calls counts once. Quoted and commented names alone are mentions. Wrapper-only input leaves the fraction null. |
| U5 | Check both output formats for private canaries. Invalid rows and logs containing code never execute commands. Use only synthetic logs for acceptance. |
| U6 | Run targeted and full pytest, CLI replay, strict architecture check and diff review in m99 slots. Repeat impact checks on the final graph. |

## Initial impact

The pre-change MCP graph was behind by the release documentation.
The Python files were unchanged and source verification succeeded.
Direct consumers of `usage.count` were the CLI dispatcher and three
tests. `usage.render` had the dispatcher and one test. The dispatcher
itself had one direct caller, `_cmd_devkit`. Preserve the two-argument
`count` contract and cover argument parsing through the real CLI.
`cli.build_parser` had six direct callers, including `cli.main`,
`cli._recipe_problem` and four tests. Only the Claude reader called
`usage._uses_cli`. Exercise both command scanners when sharing that logic.
