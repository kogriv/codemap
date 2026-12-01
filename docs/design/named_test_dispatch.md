# R1-C107 — named dispatch in tests and covers

**Preregistered 2026-11-24 before corpus review and implementation.**
[Gap](../../gaps/named_test_dispatch_2026-11-24.md).

## Corpus check

Use the first eight distinct scored repositories in the frozen R1-C93
RepoBench results, in `repo_order`, at their recorded commits. Count readable
Python files, test files, literal registrar and dispatch call sites, and
pairable source-evidenced registries. Flag same strings across different
receivers, calls to external framework APIs and incomplete evidence. Review
the candidate sites from the source and report partial checkouts or size
limits. The sample describes these trees. Click at the R1-C132 revision is
a separate comparison for a framework-managed command name. Keep the audit
on m99, with aggregate counts and public file locations in the project.

## First supported shape

In a full repo-scoped build, a test or its helper may call a stable core
registry instance with an unchanged string literal. The registrar and
dispatcher must share a source-visible instance mapping. The decorator
factory stores its callable under the registration argument, and the
dispatcher directly invokes the callable indexed by its argument in the
same attribute. Payload arguments may follow the key and be passed through
to the handler. Resolve simple, stable imported names, module aliases and
direct aliases of the bound registrar. An example of the latter is
`command = api.command` followed by `@command("status")`. Bind the target by
canonical instance and exact key; allow only one known function handler.

Decline dynamic keys, duplicate registrations, unstable names and locally
shadowed imports, unknown storage or receivers, and unsupported wrapper
shapes. Match identities from evidence rather than method names or equal
strings alone. This is static evidence of a potential call. Both text and
JSON/MCP preserve the existing reachability caveat and distinguish weaker
dispatch evidence from an ordinary direct call.

Use a distinct `calls:named-dispatch` route graded `heuristic`. Reuse the
existing test walks and exact-only filtering. Keep ordinary calls distinct.
Compute the edges in the existing full-consumer path so a freshly computed
or incrementally updated core supplies the same evidence. Thin mode has no
test function nodes. Older graphs load and need a rebuild for this route.

## Acceptance

| ID | Evidence |
| --- | --- |
| N1 | A synthetic test's literal dispatch actually calls the registered function. Released baseline misses that function in `tests` and `covers`; the candidate reaches it through the same registry in both directions, including a helper and a registrar alias. |
| N2 | Two instances of even the same registry class may register identical keys. Each test reaches its own handler only. Duplicate keys, dynamic keys, shadows, an unrelated similarly named method, and lookups with unsupported bindings produce no named edge. |
| N3 | Fast/deep identify the same named edges on fixed fixtures. Ordinary calls retain route/grade, deduplication is deterministic, `tests` marks heuristic-only paths, and exact-only caller queries exclude the new route. CLI and MCP surfaces stay compatible. |
| N4 | Compare full and incremental repo builds after changing a handler's key, replacing a consumer's key, and removing the registration. No stale named edge remains. Thin builds and old graphs stay readable. |
| N5 | Publish the corpus check, the pinned baseline replay and the verified candidate. Run targeted and full tests, current architecture check and change review on m99 in a tgsh-coordinated slot. Run implementation on k99 via Codex `pde`. The historical 359/361 is separate until its source can be replayed. |

[Acceptance results and change review](../../research/bench/r1c107/RESULTS.md).
