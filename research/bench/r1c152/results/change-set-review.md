# Change-set review

**48 changed symbol(s)**; blast by root: {'core': 57, 'tests': 32}.
**Review first (high risk):** codemap.extract.behavior, codemap.model.RESOLUTIONS, tests.fixtures.literal_getattr.Active, codemap.extract.gsource._scope_nodes, codemap.extract.gsource._bound_names, codemap.extract.named_dispatch, codemap.extract.behavior.add_behavior, codemap.extract.literal_getattr._bindings, codemap.extract.union, codemap.model.BEHAVIOR_CALL_RES, tests.fixtures.literal_getattr.identity

## [high] codemap.extract.behavior
- Module-level code changed (outside any definition) — runs on import; referenced directly by 20 site(s): {'core': 6, 'tests': 14}

## [high] codemap.model.RESOLUTIONS (codemap/model.py:190)
- Consumers by root: {'core': 4, 'tests': 8}

## [high] tests.fixtures.literal_getattr.Active (tests/fixtures/literal_getattr/__init__.py:1)
- Consumers by root: {'tests': 4}
- Callers (4): tests.fixtures.literal_getattr.Runner.local, tests.fixtures.literal_getattr.inline, tests.fixtures.literal_getattr.repeated, tests.fixtures.literal_getattr.splat
- Call-site contract: 4 site(s) — check on signature change

## [high] codemap.extract.gsource._scope_nodes (codemap/extract/gsource.py:30)
- Consumers by root: {'core': 6}
- Callers (7): codemap.extract.gsource._scope_nodes, codemap.extract.literal_getattr.LiteralGetattr._methods, codemap.extract.literal_getattr.LiteralGetattr._module, codemap.extract.literal_getattr.LiteralGetattr.targets, codemap.extract.named_dispatch._Module.__init__, codemap.extract.named_dispatch._registry, codemap.extract.named_dispatch._sites
- Call-site contract: 7 site(s) — check on signature change

## [high] codemap.extract.gsource._bound_names (codemap/extract/gsource.py:40)
- Consumers by root: {'core': 4}
- Callers (4): codemap.extract.literal_getattr._bindings, codemap.extract.named_dispatch._Module.__init__, codemap.extract.named_dispatch._registry, codemap.extract.named_dispatch._sites
- Call-site contract: 4 site(s) — check on signature change

## [high] codemap.extract.named_dispatch
- Module-level code changed (outside any definition) — runs on import; referenced directly by 3 site(s): {'core': 1, 'tests': 2}

## [high] codemap.extract.behavior.add_behavior (codemap/extract/behavior.py:48)
- Consumers by root: {'core': 1, 'tests': 1}
- Callers (2): codemap.extract.griffe_extractor.add_behavioral_layer, tests.test_r1c86_incremental_repo_scope.test_every_extras_key_the_jedi_passes_stamp_is_spliced
- Call-site contract: 2 site(s) — check on signature change

## [high] codemap.extract.literal_getattr._bindings (codemap/extract/literal_getattr.py:46)
- Consumers by root: {'core': 3}
- Callers (3): codemap.extract.literal_getattr.LiteralGetattr._methods, codemap.extract.literal_getattr.LiteralGetattr._module, codemap.extract.literal_getattr.LiteralGetattr.targets
- Call-site contract: 3 site(s) — check on signature change

## [high] codemap.extract.union
- Module-level code changed (outside any definition) — runs on import; referenced directly by 3 site(s): {'core': 2, 'tests': 1}

## [high] codemap.model.BEHAVIOR_CALL_RES (codemap/model.py:170)
- Consumers by root: {'core': 2, 'tests': 1}

## [medium] codemap.extract.literal_getattr._attribute_writes (codemap/extract/literal_getattr.py:62)
- Consumers by root: {'core': 2}
- Callers (2): codemap.extract.literal_getattr.LiteralGetattr._module, codemap.extract.literal_getattr.LiteralGetattr.targets
- Call-site contract: 2 site(s) — check on signature change

## [high] tests.fixtures.literal_getattr.identity (tests/fixtures/literal_getattr/__init__.py:17)
- Consumers by root: {'tests': 1}
- Callers (1): tests.fixtures.literal_getattr.inline
- Call-site contract: 1 site(s) — check on signature change

## [medium] codemap.extract.behavior._process_function (codemap/extract/behavior.py:597)
- Consumers by root: {'core': 1}
- Callers (1): codemap.extract.behavior.add_behavior
- Call-site contract: 1 site(s) — check on signature change
- Columns: reads ['calls', 'confidence', 'resolution', 'shapes'], writes ['calls', 'complexity', 'control', 'resolution', 'shapes']

## [medium] codemap.extract.literal_getattr.LiteralGetattr (codemap/extract/literal_getattr.py:76)
- Consumers by root: {'core': 1}
- Callers (1): codemap.extract.behavior.add_behavior
- Call-site contract: 2 site(s) — check on signature change

## [medium] codemap.extract.literal_getattr.LiteralGetattr._methods (codemap/extract/literal_getattr.py:116)
- Consumers by root: {'core': 1}
- Callers (1): codemap.extract.literal_getattr.LiteralGetattr.targets
- Call-site contract: 1 site(s) — check on signature change
- Columns: reads ['*'], writes —

## [medium] codemap.extract.literal_getattr._FUNCTIONS (codemap/extract/literal_getattr.py:11)
- Consumers by root: {'core': 3}

## [medium] codemap.extract.named_dispatch._registry (codemap/extract/named_dispatch.py:113)
- Consumers by root: {'core': 1}
- Callers (1): codemap.extract.named_dispatch._RegistryIndex.__init__
- Call-site contract: 1 site(s) — check on signature change
- Columns: reads ['__init__'], writes —

## [medium] codemap.extract.literal_getattr.LiteralGetattr._class_methods (codemap/extract/literal_getattr.py:81)
- Consumers by root: {'core': 2}

## [medium] codemap.extract.literal_getattr.LiteralGetattr.modpath (codemap/extract/literal_getattr.py:79)
- Consumers by root: {'core': 2}

## [medium] codemap.extract.literal_getattr.LiteralGetattr.nodes (codemap/extract/literal_getattr.py:80)
- Consumers by root: {'core': 2}

## [medium] codemap.extract.literal_getattr.LiteralGetattr.tree (codemap/extract/literal_getattr.py:78)
- Consumers by root: {'core': 2}

## [medium] codemap.extract.literal_getattr._DEFINITIONS (codemap/extract/literal_getattr.py:12)
- Consumers by root: {'core': 2}

## [medium] codemap.extract.literal_getattr._GETATTR (codemap/extract/literal_getattr.py:13)
- Consumers by root: {'core': 2}

## [medium] codemap.extract.literal_getattr._constructor_name (codemap/extract/literal_getattr.py:37)
- Consumers by root: {'core': 1}
- Callers (1): codemap.extract.literal_getattr.LiteralGetattr.targets
- Call-site contract: 1 site(s) — check on signature change

## [medium] codemap.extract.literal_getattr._first_receiver_escapes (codemap/extract/literal_getattr.py:25)
- Consumers by root: {'core': 1}
- Callers (1): codemap.extract.literal_getattr.LiteralGetattr.targets
- Call-site contract: 1 site(s) — check on signature change

## [medium] codemap.extract.literal_getattr._lookup_operands (codemap/extract/literal_getattr.py:17)
- Consumers by root: {'core': 1}
- Callers (1): codemap.extract.literal_getattr.LiteralGetattr.targets
- Call-site contract: 1 site(s) — check on signature change

## [low] codemap.extract.gsource._LEXICAL_SCOPES (codemap/extract/gsource.py:26)
- Consumers by root: {'core': 1}

## [low] codemap.extract.literal_getattr
- Module-level code changed (outside any definition) — runs on import; referenced directly by 1 site(s): {'core': 1}

## [low] codemap.extract.literal_getattr.LiteralGetattr._module (codemap/extract/literal_getattr.py:84)
- Consumers by root: {'core': 1}

## [low] codemap.extract.literal_getattr.LiteralGetattr.targets (codemap/extract/literal_getattr.py:134)
- Columns: reads ['*', 'getattr'], writes —

## [low] codemap.extract.literal_getattr._CUSTOM_LOOKUP (codemap/extract/literal_getattr.py:14)
- Consumers by root: {'core': 1}

## [low] codemap.extract.literal_getattr.LiteralGetattr.__init__ (codemap/extract/literal_getattr.py:77)

## [low] tests.fixtures.literal_getattr
- Module-level code changed (outside any definition) — runs on import; referenced directly by 0 site(s): —

## [low] tests.fixtures.literal_getattr.Active._dispatch (tests/fixtures/literal_getattr/__init__.py:2)

## [low] tests.fixtures.literal_getattr.Runner (tests/fixtures/literal_getattr/__init__.py:11)

## [low] tests.fixtures.literal_getattr.Runner.local (tests/fixtures/literal_getattr/__init__.py:12)

## [low] tests.fixtures.literal_getattr.Spare (tests/fixtures/literal_getattr/__init__.py:6)

## [low] tests.fixtures.literal_getattr.Spare._dispatch (tests/fixtures/literal_getattr/__init__.py:7)

## [low] tests.fixtures.literal_getattr.inline (tests/fixtures/literal_getattr/__init__.py:21)

## [low] tests.fixtures.literal_getattr.repeated (tests/fixtures/literal_getattr/__init__.py:29)

## [low] tests.fixtures.literal_getattr.splat (tests/fixtures/literal_getattr/__init__.py:25)

## [low] tests.test_m4_behavior
- Module-level code changed (outside any definition) — runs on import; referenced directly by 0 site(s): —

## [low] tests.test_r1c152_literal_getattr
- Module-level code changed (outside any definition) — runs on import; referenced directly by 0 site(s): —

## [low] tests.test_r1c152_literal_getattr.test_actual_incremental_build_retains_retargets_and_drops_call (tests/test_r1c152_literal_getattr.py:277)

## [low] tests.test_r1c152_literal_getattr.test_actual_incremental_build_retains_retargets_and_drops_call.check_target (tests/test_r1c152_literal_getattr.py:286)

## [low] tests.test_r1c152_literal_getattr.test_declines_ambiguous_bindings_and_other_shapes (tests/test_r1c152_literal_getattr.py:237)

## [low] tests.test_r1c152_literal_getattr.test_literal_getattr_caller_evidence_and_outer_call_shape (tests/test_r1c152_literal_getattr.py:23)

## [low] tests.test_r1c39_edge_resolution
- Module-level code changed (outside any definition) — runs on import; referenced directly by 0 site(s): —
