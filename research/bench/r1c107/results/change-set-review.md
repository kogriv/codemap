# Change-set review

**99 changed symbol(s)**; blast by root: {'core': 101, 'tests': 95}.
**Review first (high risk):** codemap.extract.roots.extract_repo, tests.test_r1c107_named_dispatch._build, tests.test_r1c107_named_dispatch._named, codemap.model.RESOLUTIONS, codemap.query.Query.tests_for, codemap.extract.named_dispatch._RegistryIndex, tests.test_r1c107_named_dispatch.repo, codemap.devkit.DEVKIT_VERSION, codemap.extract.named_dispatch._RegistryIndex._resolve, codemap.extract.named_dispatch._scope_nodes, tests.test_r1c107_named_dispatch.payload_repo, codemap.extract.named_dispatch, codemap.query.Query.covers, codemap.extract.named_dispatch._RegistryIndex._path, codemap.extract.named_dispatch._RegistryIndex.classes, codemap.extract.named_dispatch._RegistryIndex.modules, codemap.extract.named_dispatch._body, codemap.extract.named_dispatch._bound_names, codemap.extract.named_dispatch._parameters, codemap.extract.named_dispatch._sites, codemap.extract.named_dispatch._Module, tests.fixtures.named_dispatch.commands.handlers.ordinary, tests.fixtures.named_dispatch.commands.registry.Registry, tests.fixtures.named_dispatch.tests.test_status._invoke, codemap.devkit.TEMPLATES_SHA256

## [high] codemap.extract.roots.extract_repo (codemap/extract/roots.py:100)
- Consumers by root: {'core': 1, 'tests': 41}
- Callers (42): codemap.cli._cmd_build, tests.test_fast_field_and_usage.test_fast_field_call_is_not_dead, tests.test_m6_repo_scope.full, tests.test_m6_repo_scope.test_bquant_blast_radius_spans_tests, tests.test_m6_repo_scope.test_repo_scope_deterministic, tests.test_m6_repo_scope.thin, tests.test_r1c106_dead_code.test_replaced_bindings_and_reports, tests.test_r1c107_named_dispatch._build …
- Call-site contract: 42 site(s) — check on signature change
- Columns: reads —, writes ['consumers', 'core', 'docs', 'mode', 'roots']

## [high] tests.test_r1c107_named_dispatch._build (tests/test_r1c107_named_dispatch.py:28)
- Consumers by root: {'tests': 11}
- Callers (11): tests.test_r1c107_named_dispatch.test_declines_uncertain_evidence, tests.test_r1c107_named_dispatch.test_dispatch_declines_ambiguous_payload_calls, tests.test_r1c107_named_dispatch.test_dispatch_does_not_infer_forwarding_from_signature_alone, tests.test_r1c107_named_dispatch.test_dispatch_forwards_payload_at_runtime_and_joins_on_first_key, tests.test_r1c107_named_dispatch.test_distinct_instances_helpers_and_runtime, tests.test_r1c107_named_dispatch.test_instances_can_be_constructed_through_a_class_import, tests.test_r1c107_named_dispatch.test_named_dispatch_preserves_an_existing_exact_call_pair, tests.test_r1c107_named_dispatch.test_only_surviving_handler_can_own_its_registration …
- Call-site contract: 11 site(s) — check on signature change

## [high] tests.test_r1c107_named_dispatch._named (tests/test_r1c107_named_dispatch.py:33)
- Consumers by root: {'tests': 11}
- Callers (11): tests.test_r1c107_named_dispatch.test_declines_uncertain_evidence, tests.test_r1c107_named_dispatch.test_dispatch_declines_ambiguous_payload_calls, tests.test_r1c107_named_dispatch.test_dispatch_does_not_infer_forwarding_from_signature_alone, tests.test_r1c107_named_dispatch.test_dispatch_forwards_payload_at_runtime_and_joins_on_first_key, tests.test_r1c107_named_dispatch.test_distinct_instances_helpers_and_runtime, tests.test_r1c107_named_dispatch.test_instances_can_be_constructed_through_a_class_import, tests.test_r1c107_named_dispatch.test_named_dispatch_preserves_an_existing_exact_call_pair, tests.test_r1c107_named_dispatch.test_only_surviving_handler_can_own_its_registration …
- Call-site contract: 11 site(s) — check on signature change

## [high] codemap.model.RESOLUTIONS (codemap/model.py:190)
- Consumers by root: {'core': 3, 'tests': 8}

## [high] codemap.query.Query.tests_for (codemap/query.py:1716)
- Consumers by root: {'tests': 5}
- Callers (5): tests.test_r1c107_named_dispatch.test_dispatch_forwards_payload_at_runtime_and_joins_on_first_key, tests.test_r1c107_named_dispatch.test_distinct_instances_helpers_and_runtime, tests.test_r1c107_named_dispatch.test_named_dispatch_preserves_an_existing_exact_call_pair, tests.test_r1c107_named_dispatch.test_thin_and_graph_without_route, tests.test_r1c81_protocol_dispatch.test_R1C88_a_method_outside_the_protocol_fans_out_to_those_that_have_it

## [high] codemap.extract.named_dispatch._RegistryIndex (codemap/extract/named_dispatch.py:246)
- Consumers by root: {'core': 1}
- Callers (1): codemap.extract.named_dispatch.add_named_dispatch
- Call-site contract: 13 site(s) — check on signature change

## [high] tests.test_r1c107_named_dispatch.repo (tests/test_r1c107_named_dispatch.py:41)
- Consumers by root: {'tests': 6}

## [high] codemap.devkit.DEVKIT_VERSION (codemap/devkit/__init__.py:19)
- Consumers by root: {'core': 7, 'tests': 1}

## [high] codemap.extract.named_dispatch._RegistryIndex._resolve (codemap/extract/named_dispatch.py:330)
- Consumers by root: {'core': 4}
- Callers (5): codemap.extract.named_dispatch._RegistryIndex._binding, codemap.extract.named_dispatch._RegistryIndex._find_mutations, codemap.extract.named_dispatch._RegistryIndex._register, codemap.extract.named_dispatch._RegistryIndex._resolve, codemap.extract.named_dispatch._RegistryIndex.consumer_calls
- Call-site contract: 5 site(s) — check on signature change

## [high] codemap.extract.named_dispatch._scope_nodes (codemap/extract/named_dispatch.py:112)
- Consumers by root: {'core': 3}
- Callers (4): codemap.extract.named_dispatch._Module.__init__, codemap.extract.named_dispatch._registry, codemap.extract.named_dispatch._scope_nodes, codemap.extract.named_dispatch._sites
- Call-site contract: 4 site(s) — check on signature change

## [high] tests.test_r1c107_named_dispatch.payload_repo (tests/test_r1c107_named_dispatch.py:153)
- Consumers by root: {'tests': 4}

## [high] codemap.extract.named_dispatch
- Module-level code changed (outside any definition) — runs on import; referenced directly by 3 site(s): {'core': 1, 'tests': 2}

## [high] codemap.query.Query.covers (codemap/query.py:1837)
- Consumers by root: {'tests': 2}
- Callers (2): tests.test_r1c107_named_dispatch.test_dispatch_forwards_payload_at_runtime_and_joins_on_first_key, tests.test_r1c107_named_dispatch.test_distinct_instances_helpers_and_runtime
- Columns: reads —, writes ['caveats', 'distance', 'id', 'node_id', 'symbols', 'test', 'tier', 'total', 'truncated']

## [high] codemap.extract.named_dispatch._RegistryIndex._path (codemap/extract/named_dispatch.py:295)
- Consumers by root: {'core': 3}
- Callers (3): codemap.extract.named_dispatch._RegistryIndex._binding, codemap.extract.named_dispatch._RegistryIndex._find_mutations, codemap.extract.named_dispatch._RegistryIndex._resolve
- Call-site contract: 3 site(s) — check on signature change

## [high] codemap.extract.named_dispatch._RegistryIndex.classes (codemap/extract/named_dispatch.py:249)
- Consumers by root: {'core': 6}

## [high] codemap.extract.named_dispatch._RegistryIndex.modules (codemap/extract/named_dispatch.py:248)
- Consumers by root: {'core': 6}

## [high] codemap.extract.named_dispatch._body (codemap/extract/named_dispatch.py:18)
- Consumers by root: {'core': 3}
- Callers (3): codemap.extract.named_dispatch._dispatcher, codemap.extract.named_dispatch._registrar, codemap.extract.named_dispatch._registry
- Call-site contract: 3 site(s) — check on signature change

## [high] codemap.extract.named_dispatch._bound_names (codemap/extract/named_dispatch.py:122)
- Consumers by root: {'core': 3}
- Callers (3): codemap.extract.named_dispatch._Module.__init__, codemap.extract.named_dispatch._registry, codemap.extract.named_dispatch._sites
- Call-site contract: 3 site(s) — check on signature change

## [high] codemap.extract.named_dispatch._parameters (codemap/extract/named_dispatch.py:23)
- Consumers by root: {'core': 3}
- Callers (3): codemap.extract.named_dispatch._dispatcher, codemap.extract.named_dispatch._registrar, codemap.extract.named_dispatch._registry
- Call-site contract: 3 site(s) — check on signature change

## [high] codemap.extract.named_dispatch._sites (codemap/extract/named_dispatch.py:412)
- Consumers by root: {'core': 3}
- Callers (3): codemap.extract.named_dispatch._RegistryIndex._find_mutations, codemap.extract.named_dispatch._RegistryIndex._register, codemap.extract.named_dispatch._RegistryIndex.consumer_calls
- Call-site contract: 3 site(s) — check on signature change

## [high] codemap.extract.named_dispatch._Module (codemap/extract/named_dispatch.py:204)
- Consumers by root: {'core': 2}
- Callers (2): codemap.extract.named_dispatch._RegistryIndex.__init__, codemap.extract.named_dispatch.add_named_dispatch
- Call-site contract: 3 site(s) — check on signature change

## [medium] codemap.extract.named_dispatch._RegistryIndex._binding (codemap/extract/named_dispatch.py:304)
- Consumers by root: {'core': 2}
- Callers (2): codemap.extract.named_dispatch._RegistryIndex._path, codemap.extract.named_dispatch._RegistryIndex._resolve
- Call-site contract: 2 site(s) — check on signature change

## [medium] codemap.extract.named_dispatch._mapping_slot (codemap/extract/named_dispatch.py:33)
- Consumers by root: {'core': 2}
- Callers (2): codemap.extract.named_dispatch._dispatcher, codemap.extract.named_dispatch._registrar
- Call-site contract: 2 site(s) — check on signature change

## [medium] codemap.query.Query._named_dispatch (codemap/query.py:217)
- Consumers by root: {'core': 4}

## [high] tests.fixtures.named_dispatch.commands.handlers.ordinary (tests/fixtures/named_dispatch/commands/handlers.py:9)
- Consumers by root: {'tests': 1}
- Callers (1): tests.fixtures.named_dispatch.commands.handlers.public_status
- Call-site contract: 1 site(s) — check on signature change

## [high] tests.fixtures.named_dispatch.commands.registry.Registry (tests/fixtures/named_dispatch/commands/registry.py:1)
- Consumers by root: {'tests': 1}
- Callers (1): tests.fixtures.named_dispatch.commands.registry
- Call-site contract: 1 site(s) — check on signature change

## [high] tests.fixtures.named_dispatch.tests.test_status._invoke (tests/fixtures/named_dispatch/tests/test_status.py:6)
- Consumers by root: {'tests': 1}
- Callers (1): tests.fixtures.named_dispatch.tests.test_status.test_public
- Call-site contract: 1 site(s) — check on signature change

## [high] codemap.devkit.TEMPLATES_SHA256 (codemap/devkit/__init__.py:23)
- Consumers by root: {'tests': 1}

## [medium] codemap.extract.named_dispatch._RegistryIndex.mutated (codemap/extract/named_dispatch.py:252)
- Consumers by root: {'core': 3}

## [medium] codemap.extract.named_dispatch._RegistryIndex.registrations (codemap/extract/named_dispatch.py:250)
- Consumers by root: {'core': 3}

## [medium] codemap.extract.named_dispatch._RegistryIndex.uncertain (codemap/extract/named_dispatch.py:251)
- Consumers by root: {'core': 3}

## [medium] codemap.extract.named_dispatch._registry (codemap/extract/named_dispatch.py:139)
- Consumers by root: {'core': 1}
- Callers (1): codemap.extract.named_dispatch._RegistryIndex.__init__
- Call-site contract: 1 site(s) — check on signature change
- Columns: reads ['__init__'], writes —

## [medium] codemap.extract.named_dispatch.add_named_dispatch (codemap/extract/named_dispatch.py:451)
- Consumers by root: {'core': 1}
- Callers (1): codemap.extract.roots.extract_repo
- Call-site contract: 1 site(s) — check on signature change
- Columns: reads —, writes ['resolution']

## [medium] codemap.extract.roots._scan_consumer_module (codemap/extract/roots.py:283)
- Consumers by root: {'core': 1}
- Callers (1): codemap.extract.roots._scan_consumer_root
- Call-site contract: 1 site(s) — check on signature change
- Columns: reads ['called', 'local', 'shapes', 'typed'], writes ['called', 'local', 'resolution', 'root', 'shapes', 'typed']

## [medium] codemap.query.Query._tests_envelope (codemap/query.py:1795)
- Consumers by root: {'core': 1}
- Callers (1): codemap.query.Query.tests_for
- Call-site contract: 1 site(s) — check on signature change
- Columns: reads ['caveats'], writes ['caveats', 'confidence', 'count', 'distance', 'next_band', 'symbol', 'tests', 'tier', 'total', 'total_at_distance', 'truncated']

## [medium] codemap.extract.named_dispatch._Dispatcher (codemap/extract/named_dispatch.py:54)
- Consumers by root: {'core': 1}
- Callers (1): codemap.extract.named_dispatch._dispatcher
- Call-site contract: 1 site(s) — check on signature change

## [medium] codemap.extract.named_dispatch._FUNCTIONS (codemap/extract/named_dispatch.py:13)
- Consumers by root: {'core': 2}

## [medium] codemap.extract.named_dispatch._Instance (codemap/extract/named_dispatch.py:191)
- Consumers by root: {'core': 3}
- Callers (1): codemap.extract.named_dispatch._RegistryIndex._binding
- Call-site contract: 1 site(s) — check on signature change

## [medium] codemap.extract.named_dispatch._Method (codemap/extract/named_dispatch.py:198)
- Consumers by root: {'core': 5}
- Callers (1): codemap.extract.named_dispatch._RegistryIndex._resolve
- Call-site contract: 1 site(s) — check on signature change

## [medium] codemap.extract.named_dispatch._Module._imports (codemap/extract/named_dispatch.py:232)
- Consumers by root: {'core': 1}
- Callers (1): codemap.extract.named_dispatch._Module.__init__
- Call-site contract: 1 site(s) — check on signature change

## [medium] codemap.extract.named_dispatch._Module.bindings (codemap/extract/named_dispatch.py:207)
- Consumers by root: {'core': 2}

## [medium] codemap.extract.named_dispatch._Module.counts (codemap/extract/named_dispatch.py:209)
- Consumers by root: {'core': 2}

## [medium] codemap.extract.named_dispatch._Module.lines (codemap/extract/named_dispatch.py:208)
- Consumers by root: {'core': 2}

## [medium] codemap.extract.named_dispatch._RegistryIndex._find_mutations (codemap/extract/named_dispatch.py:341)
- Consumers by root: {'core': 1}
- Callers (1): codemap.extract.named_dispatch._RegistryIndex.__init__
- Call-site contract: 1 site(s) — check on signature change

## [medium] codemap.extract.named_dispatch._RegistryIndex._register (codemap/extract/named_dispatch.py:359)
- Consumers by root: {'core': 1}
- Callers (1): codemap.extract.named_dispatch._RegistryIndex.__init__
- Call-site contract: 1 site(s) — check on signature change

## [medium] codemap.extract.named_dispatch._dispatcher (codemap/extract/named_dispatch.py:79)
- Consumers by root: {'core': 1}
- Callers (1): codemap.extract.named_dispatch._registry
- Call-site contract: 1 site(s) — check on signature change

## [medium] codemap.extract.named_dispatch._literal_key (codemap/extract/named_dispatch.py:444)
- Consumers by root: {'core': 1}
- Callers (1): codemap.extract.named_dispatch._RegistryIndex._register
- Call-site contract: 1 site(s) — check on signature change

## [medium] codemap.extract.named_dispatch._registrar (codemap/extract/named_dispatch.py:41)
- Consumers by root: {'core': 1}
- Callers (1): codemap.extract.named_dispatch._registry
- Call-site contract: 1 site(s) — check on signature change

## [medium] codemap.extract.roots._scan_consumer_root (codemap/extract/roots.py:258)
- Consumers by root: {'core': 1}
- Callers (1): codemap.extract.roots.extract_repo
- Call-site contract: 1 site(s) — check on signature change

## [medium] codemap.query._NAMED_DISPATCH_CAVEAT (codemap/query.py:121)
- Consumers by root: {'core': 2}

## [low] codemap.extract.named_dispatch._Dispatcher.key (codemap/extract/named_dispatch.py:58)
- Consumers by root: {'core': 1}

## [low] codemap.extract.named_dispatch._Dispatcher.keyword_payload (codemap/extract/named_dispatch.py:60)
- Consumers by root: {'core': 1}

## [low] codemap.extract.named_dispatch._Dispatcher.positional_payload (codemap/extract/named_dispatch.py:59)
- Consumers by root: {'core': 1}

## [low] codemap.extract.named_dispatch._Dispatcher.receiver (codemap/extract/named_dispatch.py:57)
- Consumers by root: {'core': 1}

## [low] codemap.extract.named_dispatch._Module.__init__ (codemap/extract/named_dispatch.py:205)
- Columns: reads ['*'], writes —

## [low] codemap.extract.named_dispatch._SCOPES (codemap/extract/named_dispatch.py:14)
- Consumers by root: {'core': 1}

## [low] codemap.query.Query.__init__ (codemap/query.py:163)
- Columns: reads —, writes ['function', 'module', 'stub', 'type_checking']

## [low] codemap.extract.named_dispatch._Dispatcher.field (codemap/extract/named_dispatch.py:56)

## [low] codemap.extract.named_dispatch._Dispatcher.literal_key (codemap/extract/named_dispatch.py:62)

## [low] codemap.extract.named_dispatch._Instance.cls (codemap/extract/named_dispatch.py:195)

## [low] codemap.extract.named_dispatch._Instance.module (codemap/extract/named_dispatch.py:193)

## [low] codemap.extract.named_dispatch._Instance.name (codemap/extract/named_dispatch.py:194)

## [low] codemap.extract.named_dispatch._Method.instance (codemap/extract/named_dispatch.py:200)

## [low] codemap.extract.named_dispatch._Method.name (codemap/extract/named_dispatch.py:201)

## [low] codemap.extract.named_dispatch._RegistryIndex.__init__ (codemap/extract/named_dispatch.py:247)

## [low] codemap.extract.named_dispatch._RegistryIndex.consumer_calls (codemap/extract/named_dispatch.py:388)

## [low] tests.fixtures.named_dispatch.commands
- Module-level code changed (outside any definition) — runs on import; referenced directly by 0 site(s): —

## [low] tests.fixtures.named_dispatch.commands.handlers
- Module-level code changed (outside any definition) — runs on import; referenced directly by 0 site(s): —

## [low] tests.fixtures.named_dispatch.commands.handlers.private_status (tests/fixtures/named_dispatch/commands/handlers.py:20)

## [low] tests.fixtures.named_dispatch.commands.handlers.public_status (tests/fixtures/named_dispatch/commands/handlers.py:14)

## [low] tests.fixtures.named_dispatch.commands.registry
- Module-level code changed (outside any definition) — runs on import; referenced directly by 0 site(s): —

## [low] tests.fixtures.named_dispatch.commands.registry.Registry.__init__ (tests/fixtures/named_dispatch/commands/registry.py:2)

## [low] tests.fixtures.named_dispatch.commands.registry.Registry.command (tests/fixtures/named_dispatch/commands/registry.py:5)

## [low] tests.fixtures.named_dispatch.commands.registry.Registry.command.decorate (tests/fixtures/named_dispatch/commands/registry.py:6)

## [low] tests.fixtures.named_dispatch.commands.registry.Registry.dispatch (tests/fixtures/named_dispatch/commands/registry.py:12)

## [low] tests.fixtures.named_dispatch.tests.test_status
- Module-level code changed (outside any definition) — runs on import; referenced directly by 0 site(s): —

## [low] tests.fixtures.named_dispatch.tests.test_status.test_private (tests/fixtures/named_dispatch/tests/test_status.py:16)

## [low] tests.fixtures.named_dispatch.tests.test_status.test_public (tests/fixtures/named_dispatch/tests/test_status.py:11)

## [low] tests.test_r1c107_named_dispatch
- Module-level code changed (outside any definition) — runs on import; referenced directly by 0 site(s): —

## [low] tests.test_r1c107_named_dispatch.test_cli_and_mcp_envelopes (tests/test_r1c107_named_dispatch.py:225)

## [low] tests.test_r1c107_named_dispatch.test_cli_and_mcp_envelopes.check (tests/test_r1c107_named_dispatch.py:256)

## [low] tests.test_r1c107_named_dispatch.test_cli_and_mcp_envelopes.run_inline (tests/test_r1c107_named_dispatch.py:250)

## [low] tests.test_r1c107_named_dispatch.test_declines_uncertain_evidence (tests/test_r1c107_named_dispatch.py:125)

## [low] tests.test_r1c107_named_dispatch.test_dispatch_declines_ambiguous_payload_calls (tests/test_r1c107_named_dispatch.py:196)

## [low] tests.test_r1c107_named_dispatch.test_dispatch_does_not_infer_forwarding_from_signature_alone (tests/test_r1c107_named_dispatch.py:204)

## [low] tests.test_r1c107_named_dispatch.test_dispatch_forwards_payload_at_runtime_and_joins_on_first_key (tests/test_r1c107_named_dispatch.py:172)

## [low] tests.test_r1c107_named_dispatch.test_distinct_instances_helpers_and_runtime (tests/test_r1c107_named_dispatch.py:45)

## [low] tests.test_r1c107_named_dispatch.test_instances_can_be_constructed_through_a_class_import (tests/test_r1c107_named_dispatch.py:141)

## [low] tests.test_r1c107_named_dispatch.test_named_dispatch_preserves_an_existing_exact_call_pair (tests/test_r1c107_named_dispatch.py:212)

## [low] tests.test_r1c107_named_dispatch.test_only_surviving_handler_can_own_its_registration (tests/test_r1c107_named_dispatch.py:132)

## [low] tests.test_r1c107_named_dispatch.test_skips_named_dispatch_source_scan (tests/test_r1c107_named_dispatch.py:89)

## [low] tests.test_r1c107_named_dispatch.test_skips_named_dispatch_source_scan.unexpected (tests/test_r1c107_named_dispatch.py:97)

## [low] tests.test_r1c107_named_dispatch.test_thin_and_graph_without_route (tests/test_r1c107_named_dispatch.py:76)

## [low] tests.test_r1c107_named_dispatch.test_tiers_and_repeat (tests/test_r1c107_named_dispatch.py:72)

## [low] tests.test_r1c39_edge_resolution
- Module-level code changed (outside any definition) — runs on import; referenced directly by 0 site(s): —

## [low] tests.test_r1c39_edge_resolution.test_only_over_approximations_are_heuristic (tests/test_r1c39_edge_resolution.py:199)

## [low] tests.test_r1c86_incremental_repo_scope
- Module-level code changed (outside any definition) — runs on import; referenced directly by 0 site(s): —

## [low] tests.test_r1c86_incremental_repo_scope.test_named_dispatch_is_recomputed_after_an_edit (tests/test_r1c86_incremental_repo_scope.py:199)

## [low] tests.test_r1c86_incremental_repo_scope.test_named_dispatch_is_recomputed_after_an_edit.targets (tests/test_r1c86_incremental_repo_scope.py:209)
