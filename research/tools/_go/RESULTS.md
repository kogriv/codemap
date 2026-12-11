# R1-C154 — Go recipe measurements

[Protocol and frozen inputs](../../../docs/design/recipe_go.md) · [Collector and commands](README.md).

## Setup

The inputs are committed snapshots of RePlan and tgsh-open. Each natural
manifest contains 22 queries. The synthetic module supplies controls for
same-name methods, generic calls, interface dispatch, test-only calls and
an alternate build tag. The natural manifests and raw answers are retained
in the lab workspace. This report uses aggregate evidence for the
unpublished RePlan revision.

The native baseline used Go 1.26.8 with linux/amd64, CGO disabled,
`GOWORK=off`, default tags, and tests loaded separately from production.
The comparator versions were gopls 0.23.0, CodeGraph 1.6.4 and GitNexus 1.6.12.
Graph indexers operated on dedicated Go-source copies, offline, with a
four-thread CPU affinity. GitNexus used index-only mode, with no embeddings.

## Native references

`go list -json ./...` is the package import reference for this build.
Use `Imports`, `TestImports` and `XTestImports` to distinguish production
and test imports. Use gopls for symbol definitions, implementation lookup,
and static incoming and outgoing calls. An interface call identifies the
interface method at the source use. Concrete targets need separate
evidence. [gopls navigation](https://go.dev/gopls/features/navigation) ·
[Go package loading](https://pkg.go.dev/golang.org/x/tools/go/packages).

The two typed baseline runs were byte-identical on each tree. RePlan had
85 production and 82 test files in scope. tgsh-open had 10 production and
7 test files. All 44 natural queries had a native answer. The synthetic
controls passed, including absence of the tagged call by default and its
presence with `-tags alternate`. The external-test self-import in one
RePlan package was excluded under the package-pair definition.

On the natural sample, gopls matched 8/8 definition positions and all 21
caller identities across eight symbols, combining production and test
callers for this cross-check. The two interface caller queries matched the
named interface methods. Across four interface implementation queries,
gopls matched all five module-local implementations, including a test
implementation, and returned four more from the standard library or
an external dependency. The typed baseline separates those scopes.
`go list` matched all 32 package pairs across 12 production and test
queries after self-pairs were removed.

## Graph results

| Tree | Tool | Exact / all queries | Scored / all queries | Matching / expected items | Extra items | Index wall time |
|---|---|---:|---:|---:|---:|---:|
| RePlan | CodeGraph | 15/22 | 21/22 | 19/43 | 0 | 3.92 s |
| RePlan | GitNexus | 17/22 | 18/22 | 38/43 | 0 | 32.11 s |
| tgsh-open | CodeGraph | 12/22 | 19/22 | 10/23 | 0 | 1.30 s |
| tgsh-open | GitNexus | 16/22 | 18/22 | 17/23 | 1 | 15.26 s |
| Synthetic | CodeGraph | 6/11 | 9/11 | 8/11 | 1 | 1.08 s |
| Synthetic | GitNexus | 3/11 | 6/11 | 3/11 | 0 | 13.78 s |

Item recall here includes native expected items on unanswered queries.
Exactness needs a complete answer and the same set. An empty set can be
exact only where the native set was also empty. See the
[machine-readable aggregate](results/summary.json) for status counts,
per-scope denominators, precision, recall and timing. The synthetic
default configuration includes the intentional out-of-scope tagged query.

- **CodeGraph.** Found 20 of the 21 natural caller identities and all five
  local implementation identities. Four natural definitions matched.
  Three use lines had multiple calls and the line-based adapter omitted
  them. One target was missing. The SQLite indexes contained Go import
  nodes but no `imports` edges on all three trees. The import projection
  returned zero of the 32 natural package pairs. The synthetic case missed
  a generic use and added an interface declaration as a caller.
- **GitNexus.** Found 18 of 21 natural caller identities and all five local
  implementation identities. One extra caller was in tgsh-open. Its import
  projection found 32/32 natural module-local pairs. Its `CALLS` projection
  used in this round has no per-use positions, so definition queries were
  unsupported. The default 256 MiB LadybugDB pool failed during the RePlan
  bulk load. A fresh index with
  `GITNEXUS_LBUG_BUFFER_POOL_SIZE=1073741824` completed and supplied the
  scored RePlan results. Runtime artifacts retain the initial failure and
  flow-analysis budget diagnostic.
- **Tools and scope.** Installation was separated from scoring. The GitNexus
  retry disabled optional ONNX CUDA downloads. A SQL ordering ambiguity in
  the initial CodeGraph adapter was corrected and all CodeGraph rows were
  rescored from the existing indexes. Neither issue is counted as a
  graph accuracy miss. Both natural subjects and the synthetic fixture
  were analyzed by both tools on m99 with network access disabled.

## Recipe decisions

Use gopls for navigation and `go list` for direct Go package imports.
CodeGraph supplies an agent-facing caller view where its coverage is
adequate for exploration. Verify a missing caller with gopls before using
it in an impact decision. GitNexus is a graph-index option for package
dependencies, with the RePlan buffer setting recorded above. The
measurements show no accuracy advantage over the stock Go tooling on
these questions. Use the architecture pilot R1-C155 to measure a layer
contract and diff review as separate capabilities.

Prior Rust scores for these versions remain in the
[Rust navigation comparison](../_rust/README.md#navigation-r1r5).

## Acceptance

The final m99 comparison held four threads in the shared slot and finished
with exit code 0. The evidence and catalog verification held a two-thread
slot. All 52 focused tests passed. The CLI showed both Go recipe rows for
`--lang go` and auto-detected Go in the tgsh-open root. A fresh MCP STDIO
server returned both rows for `advise(languages=["go"])` and gopls first
for the Go call-graph need. Rust kept its existing recipes and Python
lookup kept its Python coverage. The local lab run retains the frozen
natural manifests, the Go and candidate outputs, timings and slot logs.
