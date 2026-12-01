# Change-set review

**71 changed symbol(s)**; blast by root: {'core': 102, 'tests': 92}.
**Review first (high risk):** codemap.diagnostics.diagnostics, codemap.extract.behavior, codemap.extract.griffe_extractor, tests.test_r1c97_same_name_package.write, tests.test_r1c97_same_name_package.edges, codemap.incremental, tests.test_r1c97_same_name_package.fixture, tests.test_r1c97_same_name_package.facts, codemap.extract.gsource, codemap.extract.griffe_extractor.build_structural, codemap.extract.gsource.has_same_name_package, codemap.extract.attrflow.add_attrflow, codemap.extract.behavior._call_import, codemap.extract.behavior._deep_then_fast, codemap.extract.behavior._resolve, codemap.extract.behavior.add_behavior, codemap.extract.griffe_extractor._source_import_targets, codemap.extract.gsource.flat_known_modules, codemap.extract.gsource.scope_imports, codemap.extract.gsource.source_bindings, codemap.incremental._affected_modules, codemap.extract.behavior._collect_nested_calls, codemap.extract.gsource.SameNameLayout.root, codemap.extract.attrflow

## [high] codemap.diagnostics.diagnostics (codemap/diagnostics.py:466)
- Consumers by root: {'core': 6, 'tests': 20}
- Callers (26): codemap.cli._cmd_build, codemap.diagnostics.render_lines, codemap.serve.api_surface.build_api_surface, codemap.serve.audit.build_dead_code, codemap.serve.audit.build_dependencies, codemap.serve.session.Session._op_stats, tests.test_r1c109_namespace_source.test_e2_a_migration_named_by_number_is_read_under_a_namespace_app, tests.test_r1c21_flat_layout.test_a_real_package_is_untouched …
- Call-site contract: 26 site(s) — check on signature change

## [high] codemap.extract.behavior
- Module-level code changed (outside any definition) — runs on import; referenced directly by 20 site(s): {'core': 6, 'tests': 14}

## [high] codemap.extract.griffe_extractor
- Module-level code changed (outside any definition) — runs on import; referenced directly by 16 site(s): {'core': 3, 'tests': 13}

## [high] tests.test_r1c97_same_name_package.write (tests/test_r1c97_same_name_package.py:19)
- Consumers by root: {'tests': 9}
- Callers (9): tests.test_r1c97_same_name_package.fixture, tests.test_r1c97_same_name_package.test_build_and_stored_stats_diagnostic, tests.test_r1c97_same_name_package.test_collision_does_not_override_independent_bindings, tests.test_r1c97_same_name_package.test_direct_attribute_reads_follow_the_same_binding, tests.test_r1c97_same_name_package.test_exact_destination_and_package_comparator, tests.test_r1c97_same_name_package.test_import_operands_and_other_layouts, tests.test_r1c97_same_name_package.test_incremental_add_and_remove_collision, tests.test_r1c97_same_name_package.test_namespace_inner_and_incremental_collision …
- Call-site contract: 9 site(s) — check on signature change

## [high] tests.test_r1c97_same_name_package.edges (tests/test_r1c97_same_name_package.py:38)
- Consumers by root: {'tests': 7}
- Callers (7): tests.test_r1c97_same_name_package.facts, tests.test_r1c97_same_name_package.test_collision_does_not_override_independent_bindings, tests.test_r1c97_same_name_package.test_direct_attribute_reads_follow_the_same_binding, tests.test_r1c97_same_name_package.test_exact_destination_and_package_comparator, tests.test_r1c97_same_name_package.test_import_operands_and_other_layouts, tests.test_r1c97_same_name_package.test_incremental_add_and_remove_collision, tests.test_r1c97_same_name_package.test_namespace_inner_and_incremental_collision
- Call-site contract: 7 site(s) — check on signature change

## [high] codemap.incremental
- Module-level code changed (outside any definition) — runs on import; referenced directly by 9 site(s): {'core': 1, 'tests': 8}

## [high] tests.test_r1c97_same_name_package.fixture (tests/test_r1c97_same_name_package.py:26)
- Consumers by root: {'tests': 6}
- Callers (6): tests.test_r1c97_same_name_package.test_build_and_stored_stats_diagnostic, tests.test_r1c97_same_name_package.test_collision_does_not_override_independent_bindings, tests.test_r1c97_same_name_package.test_direct_attribute_reads_follow_the_same_binding, tests.test_r1c97_same_name_package.test_exact_destination_and_package_comparator, tests.test_r1c97_same_name_package.test_import_operands_and_other_layouts, tests.test_r1c97_same_name_package.test_incremental_add_and_remove_collision
- Call-site contract: 6 site(s) — check on signature change

## [high] tests.test_r1c97_same_name_package.facts (tests/test_r1c97_same_name_package.py:42)
- Consumers by root: {'tests': 5}
- Callers (5): tests.test_r1c97_same_name_package.test_collision_does_not_override_independent_bindings, tests.test_r1c97_same_name_package.test_exact_destination_and_package_comparator, tests.test_r1c97_same_name_package.test_import_operands_and_other_layouts, tests.test_r1c97_same_name_package.test_incremental_add_and_remove_collision, tests.test_r1c97_same_name_package.test_namespace_inner_and_incremental_collision
- Call-site contract: 5 site(s) — check on signature change

## [high] codemap.extract.gsource
- Module-level code changed (outside any definition) — runs on import; referenced directly by 9 site(s): {'core': 7, 'tests': 2}

## [high] codemap.extract.griffe_extractor.build_structural (codemap/extract/griffe_extractor.py:229)
- Consumers by root: {'core': 3, 'tests': 1}
- Callers (4): codemap.extract.griffe_extractor._sample_worker, codemap.extract.griffe_extractor.extract, codemap.incremental.update_graph, tests.test_r1c86_incremental_repo_scope.test_every_extras_key_the_jedi_passes_stamp_is_spliced
- Call-site contract: 4 site(s) — check on signature change
- Columns: reads ['inputs'], writes ['ambiguous_imports', 'inputs']

## [high] codemap.extract.gsource.has_same_name_package (codemap/extract/gsource.py:263)
- Consumers by root: {'core': 2, 'tests': 1}
- Callers (3): codemap.extract.gsource.flat_known_modules, codemap.incremental._affected_modules, tests.test_r1c97_same_name_package.test_same_name_namespace_requires_source_under_actual_path
- Call-site contract: 3 site(s) — check on signature change

## [high] codemap.extract.attrflow.add_attrflow (codemap/extract/attrflow.py:59)
- Consumers by root: {'core': 1, 'tests': 1}
- Callers (2): codemap.extract.griffe_extractor.add_behavioral_layer, tests.test_r1c86_incremental_repo_scope.test_every_extras_key_the_jedi_passes_stamp_is_spliced
- Call-site contract: 2 site(s) — check on signature change
- Columns: reads ['out'], writes ['access', 'attr_access', 'out', 'resolution', 'resolved', 'unresolved']

## [high] codemap.extract.behavior._call_import (codemap/extract/behavior.py:776)
- Consumers by root: {'core': 3}
- Callers (3): codemap.extract.attrflow._own_attr_uses, codemap.extract.behavior._deep_then_fast, codemap.extract.behavior._resolve
- Call-site contract: 3 site(s) — check on signature change

## [high] codemap.extract.behavior._deep_then_fast (codemap/extract/behavior.py:537)
- Consumers by root: {'core': 3}
- Callers (3): codemap.extract.behavior._collect_nested_calls, codemap.extract.behavior._process_class_bodies, codemap.extract.behavior.add_behavior
- Call-site contract: 3 site(s) — check on signature change

## [high] codemap.extract.behavior._resolve (codemap/extract/behavior.py:789)
- Consumers by root: {'core': 3}
- Callers (3): codemap.extract.behavior._collect_nested_calls, codemap.extract.behavior._process_class_bodies, codemap.extract.behavior.add_behavior
- Call-site contract: 3 site(s) — check on signature change

## [high] codemap.extract.behavior.add_behavior (codemap/extract/behavior.py:47)
- Consumers by root: {'core': 1, 'tests': 1}
- Callers (2): codemap.extract.griffe_extractor.add_behavioral_layer, tests.test_r1c86_incremental_repo_scope.test_every_extras_key_the_jedi_passes_stamp_is_spliced
- Call-site contract: 2 site(s) — check on signature change

## [high] codemap.extract.griffe_extractor._source_import_targets (codemap/extract/griffe_extractor.py:464)
- Consumers by root: {'core': 1, 'tests': 2}
- Callers (1): codemap.extract.griffe_extractor._collect_imports
- Call-site contract: 1 site(s) — check on signature change

## [high] codemap.extract.gsource.flat_known_modules (codemap/extract/gsource.py:298)
- Consumers by root: {'core': 3}
- Callers (3): codemap.extract.attrflow.add_attrflow, codemap.extract.behavior.add_behavior, codemap.extract.griffe_extractor.build_structural
- Call-site contract: 3 site(s) — check on signature change

## [high] codemap.extract.gsource.scope_imports (codemap/extract/gsource.py:176)
- Consumers by root: {'core': 2}
- Callers (3): codemap.extract.behavior._process_class_bodies, codemap.extract.gsource.module_imports, codemap.extract.gsource.scope_imports
- Call-site contract: 3 site(s) — check on signature change

## [high] codemap.extract.gsource.source_bindings (codemap/extract/gsource.py:160)
- Consumers by root: {'core': 3}
- Callers (3): codemap.extract.behavior._collect_scope_binding, codemap.extract.griffe_extractor._source_import_targets, codemap.extract.gsource.module_imports
- Call-site contract: 3 site(s) — check on signature change

## [high] codemap.incremental._affected_modules (codemap/incremental.py:152)
- Consumers by root: {'core': 1, 'tests': 1}
- Callers (2): codemap.incremental.update_graph, tests.test_r1c43_incremental_splice._affected_for
- Call-site contract: 2 site(s) — check on signature change

## [high] codemap.extract.behavior._collect_nested_calls (codemap/extract/behavior.py:1361)
- Consumers by root: {'core': 2}
- Callers (2): codemap.extract.behavior._process_class_bodies, codemap.extract.behavior.add_behavior
- Call-site contract: 2 site(s) — check on signature change
- Columns: reads ['shapes'], writes ['resolution', 'shapes']

## [high] codemap.extract.gsource.SameNameLayout.root (codemap/extract/gsource.py:189)
- Consumers by root: {'core': 5}

## [high] codemap.extract.attrflow
- Module-level code changed (outside any definition) — runs on import; referenced directly by 2 site(s): {'core': 1, 'tests': 1}

## [medium] codemap.extract.behavior._collect_scope_binding (codemap/extract/behavior.py:207)
- Consumers by root: {'core': 2}
- Callers (2): codemap.extract.behavior._local_import_maps, codemap.extract.behavior._process_class_bodies
- Call-site contract: 2 site(s) — check on signature change

## [medium] codemap.extract.behavior._local_import_maps (codemap/extract/behavior.py:159)
- Consumers by root: {'core': 2}
- Callers (2): codemap.extract.attrflow.add_attrflow, codemap.extract.behavior.add_behavior
- Call-site contract: 2 site(s) — check on signature change

## [medium] codemap.extract.griffe_extractor._collect (codemap/extract/griffe_extractor.py:661)
- Consumers by root: {'core': 1}
- Callers (2): codemap.extract.griffe_extractor._collect, codemap.extract.griffe_extractor.build_structural
- Call-site contract: 2 site(s) — check on signature change

## [medium] codemap.extract.gsource.LayoutBinding (codemap/extract/gsource.py:249)
- Consumers by root: {'core': 4}
- Callers (2): codemap.extract.gsource.bind_import, codemap.extract.gsource.module_imports
- Call-site contract: 2 site(s) — check on signature change

## [medium] codemap.extract.gsource.SameNameLayout.nodes (codemap/extract/gsource.py:192)
- Consumers by root: {'core': 4}

## [medium] codemap.extract.gsource.bind_import (codemap/extract/gsource.py:253)
- Consumers by root: {'core': 2}
- Callers (2): codemap.extract.behavior._collect_scope_binding, codemap.extract.gsource.module_imports
- Call-site contract: 2 site(s) — check on signature change

## [medium] codemap.extract.gsource.module_imports (codemap/extract/gsource.py:82)
- Consumers by root: {'core': 2}
- Callers (2): codemap.extract.attrflow.add_attrflow, codemap.extract.behavior.add_behavior
- Call-site contract: 2 site(s) — check on signature change

## [medium] codemap.diagnostics.ambiguous_imports_diagnostic (codemap/diagnostics.py:218)
- Consumers by root: {'core': 1}
- Callers (1): codemap.diagnostics.diagnostics
- Call-site contract: 1 site(s) — check on signature change
- Columns: reads ['candidates', 'source', 'target'], writes ['code', 'consequence', 'imports', 'message', 'severity']

## [medium] codemap.extract.griffe_extractor._resolve_edges (codemap/extract/griffe_extractor.py:749)
- Consumers by root: {'core': 1}
- Callers (1): codemap.extract.griffe_extractor.build_structural
- Call-site contract: 1 site(s) — check on signature change
- Columns: reads —, writes ['as', 'candidates', 'external', 'public', 'resolution', 'scope', 'source', 'target']

## [medium] codemap.extract.gsource.SameNameLayout (codemap/extract/gsource.py:185)
- Consumers by root: {'core': 1}
- Callers (1): codemap.extract.gsource.flat_known_modules
- Call-site contract: 2 site(s) — check on signature change

## [medium] codemap.extract.gsource.SameNameLayout.modules (codemap/extract/gsource.py:191)
- Consumers by root: {'core': 3}

## [medium] codemap.extract.attrflow._deep_attr (codemap/extract/attrflow.py:334)
- Consumers by root: {'core': 1}
- Callers (1): codemap.extract.attrflow._own_attr_uses
- Call-site contract: 1 site(s) — check on signature change

## [medium] codemap.extract.attrflow._own_attr_uses (codemap/extract/attrflow.py:159)
- Consumers by root: {'core': 1}
- Callers (1): codemap.extract.attrflow.add_attrflow
- Call-site contract: 1 site(s) — check on signature change

## [medium] codemap.extract.behavior._process_class_bodies (codemap/extract/behavior.py:1242)
- Consumers by root: {'core': 1}
- Callers (1): codemap.extract.behavior.add_behavior
- Call-site contract: 1 site(s) — check on signature change

## [medium] codemap.extract.behavior._resolve_jedi (codemap/extract/behavior.py:303)
- Consumers by root: {'core': 1}
- Callers (1): codemap.extract.behavior._deep_then_fast
- Call-site contract: 1 site(s) — check on signature change

## [medium] codemap.extract.behavior._resolve_name (codemap/extract/behavior.py:1092)
- Consumers by root: {'core': 1}
- Callers (1): codemap.extract.behavior._emit_name_references
- Call-site contract: 1 site(s) — check on signature change

## [medium] codemap.extract.griffe_extractor._collect_imports (codemap/extract/griffe_extractor.py:629)
- Consumers by root: {'core': 1}
- Callers (1): codemap.extract.griffe_extractor.build_structural
- Call-site contract: 1 site(s) — check on signature change

## [medium] codemap.extract.gsource.SameNameLayout._candidate (codemap/extract/gsource.py:199)
- Consumers by root: {'core': 1}
- Callers (1): codemap.extract.gsource.SameNameLayout.resolve
- Call-site contract: 1 site(s) — check on signature change

## [medium] codemap.extract.gsource.SameNameLayout.aliases (codemap/extract/gsource.py:193)
- Consumers by root: {'core': 2}

## [medium] codemap.extract.gsource.SameNameLayout.source_modules (codemap/extract/gsource.py:194)
- Consumers by root: {'core': 2}

## [medium] codemap.extract.gsource.SourceImport (codemap/extract/gsource.py:140)
- Consumers by root: {'core': 3}
- Callers (1): codemap.extract.gsource.source_bindings
- Call-site contract: 1 site(s) — check on signature change

## [medium] codemap.extract.gsource.SourceImport.name (codemap/extract/gsource.py:144)
- Consumers by root: {'core': 2}

## [medium] codemap.incremental._changed_import_sources (codemap/incremental.py:176)
- Consumers by root: {'core': 1}
- Callers (1): codemap.incremental._affected_modules
- Call-site contract: 1 site(s) — check on signature change

## [low] codemap.extract.gsource.SameNameLayout.inner (codemap/extract/gsource.py:190)
- Consumers by root: {'core': 1}

## [low] codemap.extract.gsource.SourceImport.head (codemap/extract/gsource.py:152)
- Consumers by root: {'core': 1}

## [low] codemap.extract.gsource.SourceImport.member (codemap/extract/gsource.py:143)
- Consumers by root: {'core': 1}

## [low] codemap.extract.gsource.SourceImport.module (codemap/extract/gsource.py:142)
- Consumers by root: {'core': 1}

## [low] codemap.extract.gsource.SourceImport.target (codemap/extract/gsource.py:148)
- Consumers by root: {'core': 1}

## [low] codemap.extract.griffe_extractor._Walk.aliases (codemap/extract/griffe_extractor.py:56)

## [low] codemap.extract.griffe_extractor._Walk.layout_imports (codemap/extract/griffe_extractor.py:61)

## [low] codemap.extract.griffe_extractor._Walk.modules (codemap/extract/griffe_extractor.py:60)

## [low] codemap.extract.gsource.KnownModules.same_name (codemap/extract/gsource.py:290)

## [low] codemap.extract.gsource.SameNameLayout.__init__ (codemap/extract/gsource.py:188)

## [low] codemap.extract.gsource.SameNameLayout.applies (codemap/extract/gsource.py:196)

## [low] codemap.extract.gsource.SameNameLayout.jedi_target (codemap/extract/gsource.py:235)

## [low] codemap.extract.gsource.SameNameLayout.resolve (codemap/extract/gsource.py:214)

## [low] codemap.extract.gsource.SourceImport.griffe_target (codemap/extract/gsource.py:156)

## [low] codemap.extract.gsource.SourceImport.relative (codemap/extract/gsource.py:145)

## [low] tests.test_r1c97_same_name_package
- Module-level code changed (outside any definition) — runs on import; referenced directly by 0 site(s): —

## [low] tests.test_r1c97_same_name_package.test_build_and_stored_stats_diagnostic (tests/test_r1c97_same_name_package.py:299)

## [low] tests.test_r1c97_same_name_package.test_collision_does_not_override_independent_bindings (tests/test_r1c97_same_name_package.py:73)

## [low] tests.test_r1c97_same_name_package.test_direct_attribute_reads_follow_the_same_binding (tests/test_r1c97_same_name_package.py:280)

## [low] tests.test_r1c97_same_name_package.test_exact_destination_and_package_comparator (tests/test_r1c97_same_name_package.py:47)

## [low] tests.test_r1c97_same_name_package.test_import_operands_and_other_layouts (tests/test_r1c97_same_name_package.py:142)

## [low] tests.test_r1c97_same_name_package.test_incremental_add_and_remove_collision (tests/test_r1c97_same_name_package.py:320)

## [low] tests.test_r1c97_same_name_package.test_namespace_inner_and_incremental_collision (tests/test_r1c97_same_name_package.py:211)

## [low] tests.test_r1c97_same_name_package.test_same_name_namespace_requires_source_under_actual_path (tests/test_r1c97_same_name_package.py:268)
