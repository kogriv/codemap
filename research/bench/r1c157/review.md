# Change-set review

**36 changed symbol(s)**; blast by root: {'tests': 44, 'core': 29}.
**1 changed doc page(s)** — check they still describe the code:
- `docs/devkit.md` documents codemap.cli
**Review first (high risk):** tests.test_r1c157_usage._call, tests.test_r1c157_usage._context, tests.test_r1c157_usage._write, codemap.cli.build_parser, tests.test_r1c157_usage._run, codemap.devkit.usage_codex.count, codemap.devkit.usage, codemap.devkit.usage_codex

## [high] tests.test_r1c157_usage._call (tests/test_r1c157_usage.py:20)
- Consumers by root: {'tests': 8}
- Callers (8): tests.test_r1c157_usage.test_claude_default_and_explicit_keep_original_report, tests.test_r1c157_usage.test_codex_directories, tests.test_r1c157_usage.test_mixed_requests, tests.test_r1c157_usage.test_scope_and_window_precede_global_deduplication, tests.test_r1c157_usage.test_shell_argv_and_data, tests.test_r1c157_usage.test_symlinked_transcript_is_skipped, tests.test_r1c157_usage.test_untrusted_input, tests.test_r1c157_usage.test_wrappers_only.wrapper
- Call-site contract: 8 site(s) — check on signature change

## [high] tests.test_r1c157_usage._context (tests/test_r1c157_usage.py:16)
- Consumers by root: {'tests': 8}
- Callers (8): tests.test_r1c157_usage.test_claude_default_and_explicit_keep_original_report, tests.test_r1c157_usage.test_codex_directories, tests.test_r1c157_usage.test_mixed_requests, tests.test_r1c157_usage.test_scope_and_window_precede_global_deduplication, tests.test_r1c157_usage.test_shell_argv_and_data, tests.test_r1c157_usage.test_symlinked_transcript_is_skipped, tests.test_r1c157_usage.test_untrusted_input, tests.test_r1c157_usage.test_wrappers_only
- Call-site contract: 8 site(s) — check on signature change

## [high] tests.test_r1c157_usage._write (tests/test_r1c157_usage.py:25)
- Consumers by root: {'tests': 8}
- Callers (8): tests.test_r1c157_usage.test_claude_default_and_explicit_keep_original_report, tests.test_r1c157_usage.test_codex_directories, tests.test_r1c157_usage.test_mixed_requests, tests.test_r1c157_usage.test_scope_and_window_precede_global_deduplication, tests.test_r1c157_usage.test_shell_argv_and_data, tests.test_r1c157_usage.test_symlinked_transcript_is_skipped, tests.test_r1c157_usage.test_untrusted_input, tests.test_r1c157_usage.test_wrappers_only
- Call-site contract: 8 site(s) — check on signature change

## [high] codemap.cli.build_parser (codemap/cli.py:1496)
- Consumers by root: {'core': 2, 'tests': 4}
- Callers (6): codemap.cli._recipe_problem, codemap.cli.main, tests.test_m32_watch.test_both_halves_expose_the_poll_knobs, tests.test_r1c108_devkit.test_d7_every_command_in_every_template_parses_with_the_cli_parser, tests.test_r1c114_devkit_graph.test_e5_the_help_no_longer_promises_an_unwritten_contract, tests.test_r1c70_check_graph_currency.test_the_recipe_parser_agrees_with_build_parser
- Call-site contract: 6 site(s) — check on signature change

## [high] tests.test_r1c157_usage._run (tests/test_r1c157_usage.py:30)
- Consumers by root: {'tests': 5}
- Callers (5): tests.test_r1c157_usage.test_claude_default_and_explicit_keep_original_report, tests.test_r1c157_usage.test_codex_directories, tests.test_r1c157_usage.test_mixed_requests, tests.test_r1c157_usage.test_untrusted_input, tests.test_r1c157_usage.test_wrappers_only
- Call-site contract: 5 site(s) — check on signature change

## [high] codemap.devkit.usage_codex.count (codemap/devkit/usage_codex.py:158)
- Consumers by root: {'core': 1, 'tests': 3}
- Callers (4): codemap.cli._devkit_dispatch, tests.test_r1c157_usage.test_scope_and_window_precede_global_deduplication, tests.test_r1c157_usage.test_shell_argv_and_data, tests.test_r1c157_usage.test_symlinked_transcript_is_skipped
- Call-site contract: 4 site(s) — check on signature change
- Columns: reads ['call'], writes ['basis', 'codemap', 'codemap_cli_total', 'codemap_total', 'days', 'denominator', 'diagnostics', 'files', 'fraction', 'grep_total', 'limitations', 'numerator', 'scope', 'share', 'source', 'total', 'unreadable', 'wrappers']

## [high] codemap.devkit.usage
- Module-level code changed (outside any definition) — runs on import; referenced directly by 6 site(s): {'core': 2, 'tests': 4}

## [high] codemap.devkit.usage_codex
- Module-level code changed (outside any definition) — runs on import; referenced directly by 5 site(s): {'core': 1, 'tests': 4}

## [medium] codemap.devkit.usage._shell_commands (codemap/devkit/usage.py:88)
- Consumers by root: {'core': 2}
- Callers (2): codemap.devkit.usage._uses_cli, codemap.devkit.usage_codex._shell
- Call-site contract: 2 site(s) — check on signature change

## [medium] codemap.devkit.usage._ts (codemap/devkit/usage.py:134)
- Consumers by root: {'core': 2}
- Callers (2): codemap.devkit.usage.count, codemap.devkit.usage_codex._requests
- Call-site contract: 2 site(s) — check on signature change

## [medium] codemap.devkit.usage_codex._object (codemap/devkit/usage_codex.py:39)
- Consumers by root: {'core': 2}
- Callers (2): codemap.devkit.usage_codex._classify, codemap.devkit.usage_codex._requests
- Call-site contract: 2 site(s) — check on signature change

## [medium] codemap.devkit.usage_codex._PREFIX (codemap/devkit/usage_codex.py:15)
- Consumers by root: {'core': 3}

## [medium] codemap.devkit.usage_codex._classify (codemap/devkit/usage_codex.py:110)
- Consumers by root: {'core': 1}
- Callers (1): codemap.devkit.usage_codex._observations
- Call-site contract: 1 site(s) — check on signature change
- Columns: reads ['type'], writes —

## [medium] codemap.devkit.usage_codex._observations (codemap/devkit/usage_codex.py:134)
- Consumers by root: {'core': 1}
- Callers (1): codemap.devkit.usage_codex.count
- Call-site contract: 1 site(s) — check on signature change
- Columns: reads —, writes ['duplicates', 'malformed']

## [medium] codemap.devkit.usage_codex._requests (codemap/devkit/usage_codex.py:56)
- Consumers by root: {'core': 1}
- Callers (1): codemap.devkit.usage_codex._observations
- Call-site contract: 1 site(s) — check on signature change
- Columns: reads ['type'], writes ['malformed', 'missing_scope']

## [medium] codemap.cli._devkit_dispatch (codemap/cli.py:1189)
- Consumers by root: {'core': 1}
- Callers (1): codemap.cli._cmd_devkit
- Call-site contract: 1 site(s) — check on signature change

## [medium] codemap.devkit.usage._uses_cli (codemap/devkit/usage.py:125)
- Consumers by root: {'core': 1}
- Callers (1): codemap.devkit.usage.count
- Call-site contract: 1 site(s) — check on signature change

## [medium] codemap.devkit.usage_codex._TOOL (codemap/devkit/usage_codex.py:16)
- Consumers by root: {'core': 2}

## [medium] codemap.devkit.usage_codex._scope (codemap/devkit/usage_codex.py:48)
- Consumers by root: {'core': 1}
- Callers (1): codemap.devkit.usage_codex._requests
- Call-site contract: 1 site(s) — check on signature change

## [medium] codemap.devkit.usage_codex._shell (codemap/devkit/usage_codex.py:86)
- Consumers by root: {'core': 1}
- Callers (1): codemap.devkit.usage_codex._classify
- Call-site contract: 1 site(s) — check on signature change

## [medium] codemap.devkit.usage_codex._shell_counts (codemap/devkit/usage_codex.py:147)
- Consumers by root: {'core': 1}
- Callers (1): codemap.devkit.usage_codex.count
- Call-site contract: 1 site(s) — check on signature change

## [medium] codemap.devkit.usage_codex.transcripts_dir (codemap/devkit/usage_codex.py:30)
- Consumers by root: {'core': 1}
- Callers (1): codemap.cli._devkit_dispatch
- Call-site contract: 1 site(s) — check on signature change

## [low] codemap.devkit.usage_codex._JS (codemap/devkit/usage_codex.py:19)
- Consumers by root: {'core': 1}

## [low] codemap.devkit.usage_codex._LIMITS (codemap/devkit/usage_codex.py:25)
- Consumers by root: {'core': 1}

## [low] codemap.devkit.usage_codex.render (codemap/devkit/usage_codex.py:199)
- Columns: reads ['basis', 'candidates', 'codemap', 'codemap_cli_total', 'codemap_total', 'days', 'diagnostics', 'files', 'fraction', 'grep_total', 'limitations', 'mentions_only', 'scope', 'share', 'source', 'total', 'wrappers'], writes —

## [low] codemap.devkit.usage_codex._invalid_constant (codemap/devkit/usage_codex.py:34)
- Consumers by root: {'core': 1}

## [low] tests.test_r1c157_usage
- Module-level code changed (outside any definition) — runs on import; referenced directly by 0 site(s): —

## [low] tests.test_r1c157_usage.test_claude_default_and_explicit_keep_original_report (tests/test_r1c157_usage.py:40)

## [low] tests.test_r1c157_usage.test_codex_directories (tests/test_r1c157_usage.py:63)

## [low] tests.test_r1c157_usage.test_mixed_requests (tests/test_r1c157_usage.py:93)

## [low] tests.test_r1c157_usage.test_scope_and_window_precede_global_deduplication (tests/test_r1c157_usage.py:76)

## [low] tests.test_r1c157_usage.test_shell_argv_and_data (tests/test_r1c157_usage.py:111)

## [low] tests.test_r1c157_usage.test_symlinked_transcript_is_skipped (tests/test_r1c157_usage.py:167)

## [low] tests.test_r1c157_usage.test_untrusted_input (tests/test_r1c157_usage.py:143)

## [low] tests.test_r1c157_usage.test_wrappers_only (tests/test_r1c157_usage.py:123)

## [low] tests.test_r1c157_usage.test_wrappers_only.wrapper (tests/test_r1c157_usage.py:124)
