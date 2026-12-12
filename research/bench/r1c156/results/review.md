# Change-set review

**52 changed symbol(s)**; blast by root: {'core': 13, 'tests': 65, 'r1c156': 14}.
**1 changed doc page(s)** — check they still describe the code:
- `docs/devkit.md` documents codemap.cli
**Review first (high risk):** codemap.devkit.install.init, tests.test_r1c156_hook._git, codemap.devkit.install.status, tests.test_r1c156_status._init, tests.test_r1c156_status._status, tests.test_r1c156_hook._script, tests.test_r1c156_hook._wait, tests.test_r1c156_status._set_mode, tests.test_r1c156_status.repo, codemap.devkit.hooks.currency_line, tests.test_r1c156_hook._foreground, codemap.devkit.DEVKIT_VERSION, r1c156.reproduce.drain, r1c156.reproduce.pause, r1c156.reproduce.require, r1c156.reproduce.FixtureError, r1c156.reproduce.fixture_options, r1c156.reproduce.main, r1c156.reproduce.run_fixture, r1c156.reproduce.snapshot, codemap.devkit.TEMPLATES_SHA256, r1c156.live.experiment, r1c156.reproduce.experiment

## [high] codemap.devkit.install.init (codemap/devkit/install.py:511)
- Consumers by root: {'core': 1, 'tests': 10}
- Callers (11): codemap.cli._devkit_dispatch, tests.test_r1c108_devkit.test_e6_init_writes_every_artifact_and_status_is_clean, tests.test_r1c108_devkit.test_e8_a_foreign_artifact_is_never_overwritten_and_the_hook_goes_beside_it, tests.test_r1c108_devkit.test_e8_update_keeps_the_pin_and_repin_moves_it, tests.test_r1c108_devkit.test_e8_update_rewrites_outdated_keeps_hand_edits_and_force_overwrites, tests.test_r1c114_devkit_graph._init, tests.test_r1c114_devkit_graph._init_with, tests.test_r1c114_devkit_graph.test_e6_repin_moves_the_hook_too …
- Call-site contract: 11 site(s) — check on signature change
- Columns: reads —, writes ['agents_file', 'agents_lang', 'artifacts', 'ci', 'claude_hooks', 'codex', 'consumers', 'devkit_version', 'docs', 'graph', 'hook', 'options', 'package', 'written_by']

## [high] tests.test_r1c156_hook._git (tests/test_r1c156_hook.py:55)
- Consumers by root: {'tests': 10}
- Callers (10): tests.test_r1c156_hook._foreground, tests.test_r1c156_hook.repo, tests.test_r1c156_hook.test_commits_during_build_coalesce_into_one_serialized_followup, tests.test_r1c156_hook.test_disabled_and_invalid_modes, tests.test_r1c156_hook.test_failed_or_incomplete_build_keeps_live_pair, tests.test_r1c156_hook.test_git_wait_and_process_groups, tests.test_r1c156_hook.test_graph_rename_failure_restores_metadata, tests.test_r1c156_hook.test_index_failure_is_distinct_from_publication_failure …
- Call-site contract: 10 site(s) — check on signature change

## [high] codemap.devkit.install.status (codemap/devkit/install.py:735)
- Consumers by root: {'core': 1, 'tests': 7}
- Callers (8): codemap.cli._devkit_dispatch, tests.test_r1c108_devkit.test_e6_init_writes_every_artifact_and_status_is_clean, tests.test_r1c108_devkit.test_e8_update_rewrites_outdated_keeps_hand_edits_and_force_overwrites, tests.test_r1c121_devkit_trust.test_e1_a_command_put_in_mcp_json_is_never_run, tests.test_r1c133_pin_links.test_e1_a_tracked_link_named_codemap_is_refused_and_never_reaches_the_hook, tests.test_r1c156_status._status, tests.test_r1c156_status.test_old_then_missing_hook_and_update, tests.test_r1c156_status.test_requested_mode
- Call-site contract: 8 site(s) — check on signature change
- Columns: reads —, writes ['artifacts', 'devkit_available', 'devkit_version', 'hook', 'hook_advice', 'hook_mode', 'hook_status', 'installed', 'key', 'mcp_importable', 'needs_attention', 'options', 'path', 'pin', 'pin_version', 'status']

## [high] tests.test_r1c156_status._init (tests/test_r1c156_status.py:24)
- Consumers by root: {'tests': 6}
- Callers (6): tests.test_r1c156_status.test_config_failure_is_not_unset, tests.test_r1c156_status.test_no_hook_is_fine, tests.test_r1c156_status.test_old_then_missing_hook_and_update, tests.test_r1c156_status.test_repeated_init_keeps_hook_and_local_choice, tests.test_r1c156_status.test_requested_mode, tests.test_r1c156_status.test_update_protects_existing_hook
- Call-site contract: 6 site(s) — check on signature change

## [high] tests.test_r1c156_status._status (tests/test_r1c156_status.py:29)
- Consumers by root: {'tests': 6}
- Callers (6): tests.test_r1c156_status.test_config_failure_is_not_unset, tests.test_r1c156_status.test_no_hook_is_fine, tests.test_r1c156_status.test_old_then_missing_hook_and_update, tests.test_r1c156_status.test_repeated_init_keeps_hook_and_local_choice, tests.test_r1c156_status.test_requested_mode, tests.test_r1c156_status.test_update_protects_existing_hook
- Call-site contract: 6 site(s) — check on signature change

## [high] tests.test_r1c156_hook._script (tests/test_r1c156_hook.py:50)
- Consumers by root: {'tests': 4}
- Callers (4): tests.test_r1c156_hook.repo, tests.test_r1c156_hook.test_config_error_is_not_unset, tests.test_r1c156_hook.test_graph_rename_failure_restores_metadata, tests.test_r1c156_hook.test_request_at_unlock_gets_a_followup
- Call-site contract: 4 site(s) — check on signature change

## [high] tests.test_r1c156_hook._wait (tests/test_r1c156_hook.py:81)
- Consumers by root: {'tests': 4}
- Callers (4): tests.test_r1c156_hook.test_commits_during_build_coalesce_into_one_serialized_followup, tests.test_r1c156_hook.test_git_wait_and_process_groups, tests.test_r1c156_hook.test_request_at_unlock_gets_a_followup, tests.test_r1c156_hook.test_supervisor_signal_stops_build_group
- Call-site contract: 4 site(s) — check on signature change

## [high] tests.test_r1c156_status._set_mode (tests/test_r1c156_status.py:37)
- Consumers by root: {'tests': 4}
- Callers (4): tests.test_r1c156_status.test_old_then_missing_hook_and_update, tests.test_r1c156_status.test_repeated_init_keeps_hook_and_local_choice, tests.test_r1c156_status.test_requested_mode, tests.test_r1c156_status.test_update_protects_existing_hook
- Call-site contract: 4 site(s) — check on signature change

## [high] tests.test_r1c156_status.repo (tests/test_r1c156_status.py:13)
- Consumers by root: {'tests': 7}

## [high] codemap.devkit.hooks.currency_line (codemap/devkit/hooks.py:50)
- Consumers by root: {'core': 2, 'tests': 2}
- Callers (4): codemap.devkit.hooks.brief, codemap.devkit.install.status, tests.test_r1c119_first_build.test_e4_status_gives_the_first_build_command, tests.test_r1c119_first_build.test_status_does_not_promise_a_hook_that_is_off
- Call-site contract: 4 site(s) — check on signature change

## [high] tests.test_r1c156_hook._foreground (tests/test_r1c156_hook.py:90)
- Consumers by root: {'tests': 3}
- Callers (3): tests.test_r1c156_hook.test_failed_or_incomplete_build_keeps_live_pair, tests.test_r1c156_hook.test_graph_rename_failure_restores_metadata, tests.test_r1c156_hook.test_index_failure_is_distinct_from_publication_failure
- Call-site contract: 3 site(s) — check on signature change

## [high] codemap.devkit.DEVKIT_VERSION (codemap/devkit/__init__.py:19)
- Consumers by root: {'core': 7, 'tests': 1}

## [high] r1c156.reproduce.drain (research/bench/r1c156/reproduce.py:56)
- Consumers by root: {'r1c156': 2}
- Callers (2): r1c156.reproduce.experiment, r1c156.reproduce.run_fixture
- Call-site contract: 2 site(s) — check on signature change

## [high] r1c156.reproduce.pause (research/bench/r1c156/reproduce.py:50)
- Consumers by root: {'r1c156': 2}
- Callers (2): r1c156.reproduce.drain, r1c156.reproduce.experiment
- Call-site contract: 2 site(s) — check on signature change

## [high] r1c156.reproduce.require (research/bench/r1c156/reproduce.py:45)
- Consumers by root: {'r1c156': 2}
- Callers (2): r1c156.reproduce.experiment, r1c156.reproduce.run_fixture
- Call-site contract: 2 site(s) — check on signature change

## [high] r1c156.reproduce.FixtureError (research/bench/r1c156/reproduce.py:41)
- Consumers by root: {'r1c156': 2}
- Callers (1): r1c156.reproduce.require
- Call-site contract: 1 site(s) — check on signature change

## [high] r1c156.reproduce.fixture_options (research/bench/r1c156/reproduce.py:89)
- Consumers by root: {'r1c156': 1}
- Callers (1): r1c156.reproduce.run_fixture
- Call-site contract: 1 site(s) — check on signature change

## [high] r1c156.reproduce.main (research/bench/r1c156/reproduce.py:241)
- Consumers by root: {'r1c156': 1}
- Callers (1): r1c156.reproduce
- Call-site contract: 1 site(s) — check on signature change

## [high] r1c156.reproduce.run_fixture (research/bench/r1c156/reproduce.py:213)
- Consumers by root: {'r1c156': 1}
- Callers (1): r1c156.reproduce.main
- Call-site contract: 1 site(s) — check on signature change

## [high] r1c156.reproduce.snapshot (research/bench/r1c156/reproduce.py:78)
- Consumers by root: {'r1c156': 1}
- Callers (1): r1c156.reproduce.experiment
- Call-site contract: 1 site(s) — check on signature change

## [high] codemap.devkit.TEMPLATES_SHA256 (codemap/devkit/__init__.py:23)
- Consumers by root: {'tests': 1}

## [medium] codemap.devkit.install._hook_mode (codemap/devkit/install.py:269)
- Consumers by root: {'core': 1}
- Callers (1): codemap.devkit.install._hook_status
- Call-site contract: 1 site(s) — check on signature change

## [medium] codemap.devkit.install._hook_status (codemap/devkit/install.py:703)
- Consumers by root: {'core': 1}
- Callers (1): codemap.devkit.install.status
- Call-site contract: 1 site(s) — check on signature change

## [high] r1c156.live.experiment (research/bench/r1c156/live.py:21)
- Consumers by root: {'r1c156': 1}

## [high] r1c156.reproduce.experiment (research/bench/r1c156/reproduce.py:102)
- Consumers by root: {'r1c156': 1}

## [low] r1c156.live
- Module-level code changed (outside any definition) — runs on import; referenced directly by 0 site(s): —

## [low] r1c156.live.experiment.commit (research/bench/r1c156/live.py:39)

## [low] r1c156.live.experiment.resolve (research/bench/r1c156/live.py:68)

## [low] r1c156.live.experiment.scope (research/bench/r1c156/live.py:50)

## [low] r1c156.reproduce
- Module-level code changed (outside any definition) — runs on import; referenced directly by 0 site(s): —

## [low] r1c156.reproduce.experiment.commit (research/bench/r1c156/reproduce.py:106)

## [low] r1c156.reproduce.run_fixture.run (research/bench/r1c156/reproduce.py:226)

## [low] r1c156.reproduce.snapshot.digest (research/bench/r1c156/reproduce.py:79)

## [low] tests.test_r1c156_hook
- Module-level code changed (outside any definition) — runs on import; referenced directly by 0 site(s): —

## [low] tests.test_r1c156_hook.repo (tests/test_r1c156_hook.py:60)

## [low] tests.test_r1c156_hook.test_commits_during_build_coalesce_into_one_serialized_followup (tests/test_r1c156_hook.py:197)

## [low] tests.test_r1c156_hook.test_config_error_is_not_unset (tests/test_r1c156_hook.py:148)

## [low] tests.test_r1c156_hook.test_disabled_and_invalid_modes (tests/test_r1c156_hook.py:138)

## [low] tests.test_r1c156_hook.test_failed_or_incomplete_build_keeps_live_pair (tests/test_r1c156_hook.py:159)

## [low] tests.test_r1c156_hook.test_git_wait_and_process_groups (tests/test_r1c156_hook.py:95)

## [low] tests.test_r1c156_hook.test_graph_rename_failure_restores_metadata (tests/test_r1c156_hook.py:177)

## [low] tests.test_r1c156_hook.test_index_failure_is_distinct_from_publication_failure (tests/test_r1c156_hook.py:188)

## [low] tests.test_r1c156_hook.test_request_at_unlock_gets_a_followup (tests/test_r1c156_hook.py:212)

## [low] tests.test_r1c156_hook.test_supervisor_signal_stops_build_group (tests/test_r1c156_hook.py:123)

## [low] tests.test_r1c156_status
- Module-level code changed (outside any definition) — runs on import; referenced directly by 0 site(s): —

## [low] tests.test_r1c156_status.test_config_failure_is_not_unset (tests/test_r1c156_status.py:59)

## [low] tests.test_r1c156_status.test_config_failure_is_not_unset.fail (tests/test_r1c156_status.py:63)

## [low] tests.test_r1c156_status.test_no_hook_is_fine (tests/test_r1c156_status.py:86)

## [low] tests.test_r1c156_status.test_old_then_missing_hook_and_update (tests/test_r1c156_status.py:93)

## [low] tests.test_r1c156_status.test_repeated_init_keeps_hook_and_local_choice (tests/test_r1c156_status.py:75)

## [low] tests.test_r1c156_status.test_requested_mode (tests/test_r1c156_status.py:42)

## [low] tests.test_r1c156_status.test_update_protects_existing_hook (tests/test_r1c156_status.py:114)
