# R1-C155 — Go architecture pilot results

Accepted on 2026-12-11. [Design and pinned inputs](../../../docs/design/go_architecture_pilot.md)
· [Prototype commands](README.md) · [Measured data](results/summary.json).

## Contract and Go gate

The pilot derives a production import rule from RePlan's documented pure
domain model. The checked-in pilot policy applies the rule to
`internal/domain` and direct imports within the module.

| Input | Package graph | Pilot verdict | RePlan Go race suite |
|---|---:|---|---|
| RePlan, clean | 8 packages, 14 edges | Pass | Pass, 8 packages |
| RePlan, domain imports standard-library strings | 8 packages, 14 edges | Pass | — |
| RePlan, domain imports the YAML storage renderer | 8 packages, 15 edges | One violation | Pass, 8 packages |
| tgsh-open | 5 packages, 6 edges | Unconfigured | — |

The violation named rule `domain-local`, both packages, the import and
`internal/domain/codemap_pilot.go:3`. Both mutations just add an import and a
blank-identifier function reference in an isolated copy. The YAML renderer
is a leaf in the production graph, so the forbidden import adds no cycle.
The clean and forbidden copies both passed `go test -race -count=1 ./...`
on Go 1.26.8, linux/amd64, with CGO enabled for race testing. These were
the native race suites. Other RePlan CI jobs were outside the pilot.

## Review

The snapshots used Go 1.26.8, linux/amd64, CGO disabled, default tags and
`GOWORK=off`. Their package and edge sets agreed exactly with separate
`go list` results for all eight trees. For each diff, a separate
fixed-point walk over saved `go list` output verified the package scope,
distances and chains. Test-only paths were kept separate from production
seeds.

| Diff | Changed package | Direct dependents | Transitive dependents |
|---|---|---|---|
| RePlan, planted import | Domain | App, file store, CLI | — |
| RePlan, display helper control | Display helper | App, reports | File store, CLI |
| RePlan, historical validation change | App | File store, CLI | — |
| tgsh-open, historical database change | Inventory database | CLI | — |

The RePlan historical diff had one production path, four test paths and
two other paths. The tgsh-open diff had two production paths, one test
path and two other paths. Both baseline snapshots and all four reviews
were byte-identical across repeats. Eleven synthetic tests passed,
including inactive tags, test-only paths, deleted files, malformed
inputs and a false reachability path that would appear when combining
base and head edges before traversing them.

## Timing

Median wall times over nine warm runs after one warm-up, including
process startup, with affinity limited to two CPU threads on m99.
Review uses already captured graphs. Snapshot captures one revision.

| Tree | Native Go package listing | Snapshot | Saved-graph review |
|---|---:|---:|---:|
| RePlan | 164.9 ms | 165.6 ms | 3.5 ms |
| tgsh-open | 365.4 ms | 366.0 ms | 3.5 ms |

Native race suites and prototype acceptance ran with four threads in the
shared m99 allocator. All three slot phases ended successfully. Exact
inputs, raw outputs and commands are retained in the lab workspace.

## Product decision

The [comparison with ready-made tools](TOOL_COMPARISON.md) supplies the
follow-up adoption decision. The pilot below establishes feasibility.

The pilot supports integration of a package-level Go contract into
`check` and a package-level diff scope into `review`. The CI benefit is
a precise failure for a compilable layer violation. The review benefit
is a reproducible list of affected packages with dependency chains and
separate test-only paths. Reuse production metadata from the Go toolchain
and tie each graph to its build configuration.

Keep the first product design to one Go module and an explicit production
import policy. Go workspaces, cross-module impact, CGO-enabled graphs, and
platform/tag coverage beyond the selected configuration need separate
validation. Changes to `go.mod` or build settings need their own review
status. Package reachability also leaves symbol-level test selection
and runtime dispatch outside this pilot's evidence.
