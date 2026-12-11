# R1-C154 Go collection

[Measurements and recipe decisions](RESULTS.md).

The [preregistered protocol](../../../docs/design/recipe_go.md) defines the scored
universe and the m99 collection process. This standalone Go module pins
`golang.org/x/tools` at v0.53.0 with checksums and suggests Go 1.26.8. The
collector needs Python 3.10+ and uses the standard library. The graph versions
are CodeGraph 1.6.4 and GitNexus 1.6.12. Record the separate gopls version and
sample checks alongside the run.

## Native smoke run

From the Codemap checkout, with Go 1.26.8 available on PATH and the pinned
dependencies available in the module cache:

```sh
cd research/tools/_go
out=$(mktemp -d)
export GOCACHE="$out/go-cache" GOTOOLCHAIN=local GOWORK=off GOPACKAGESDRIVER=off
export GOOS=linux GOARCH=amd64 CGO_ENABLED=0 GOFLAGS= GOPROXY=off GOMAXPROCS=2
go build -mod=readonly -o "$out/go-baseline" .
"$out/go-baseline" -root fixture -manifest fixture/queries.json > "$out/native.json"
"$out/go-baseline" -root fixture -manifest fixture/queries.json > "$out/native-repeat.json"
cmp "$out/native.json" "$out/native-repeat.json"
"$out/go-baseline" -root fixture -manifest fixture/queries.json -tags alternate > "$out/native-alternate.json"
"$out/go-baseline" -root fixture -manifest fixture/queries.json -tests=false > "$out/native-no-tests.json"
printf '%s\n' "$out"
```

With a cold module cache, provision the pinned harness dependencies and the
corpus dependencies before entering the offline environment. On m99 set
`GOMODCACHE` and `GOCACHE` outside the source trees. Set the Go build environment
to the recorded corpus configuration, including its CGO setting and acquired
concurrency limit. Use a standalone module root. For a corpus run, pass the
absolute path to the frozen manifest and supply `-revision "$revision"`. The
collector records the supplied revision and the effective Go environment.
Package load and type errors exit nonzero and leave the diagnosis on stderr.

## Manifest

Supply a JSON object with a `queries` array. Use unique IDs, one query kind per
entry, and a `scope` of `production` or `test`. The external
[fixture manifest](fixture/queries.json) demonstrates all four forms.

| Kind | Query fields | Native answer |
| --- | --- | --- |
| `definition` | `use` with relative `file`, one-based `line` and byte `column` of the callee identifier | Declaration with one-based line and byte column |
| `callers` | `target` with declaration `file`, `line`, `name`, full `package`, and `receiver` for methods | Direct declaring caller and typed target pairs |
| `implementations` | `target` with the named interface's declaration coordinates, name and package | Concrete package-level named types and `pointer_only` |
| `imports` | `package` with the full import path of the importing package | Directed module-local package pairs |

Use slash-separated paths relative to the module root. Method receivers use
the declaring type name, prefixed with `*` for pointer receivers and without
type arguments. A target declaration may also specify `column`.
Freeze queries before running candidate tools. Use the same native JSON to
supply their manifest and active file and declaration inventory. Graph
collection uses the inventory to normalize returned coordinates and identify
the requested target, without consulting the native answer sets.

Production and test classify the declaration or use file as appropriate.
Test imports come from `_test.go` files, including external tests, and are
attributed to the package under test. A pair can appear in both scopes. The
fixture's `tagged-call` should be missing with default tags and resolve with
`alternate`; the tagged function also enters the caller set. The test-only
caller is separate from the production callers. `Runner.Run` is an interface
dispatch target, and `*A` and `B` are concrete implementation findings.
The native caller grouping attributes closures to their enclosing named
function. Package initializer calls without a declaring function make the
caller answer unsupported and preserve any named callers found. Function
values, conversions and builtins are outside typed direct calls. Generic
calls resolve to the original declaration. G3 uses method sets of declared
types and does not enumerate generic instantiations or aliases. Generated
files, compiler-rewritten cgo files outside the source root, vendor and
external source are excluded from normalized native identities.

Cross-check the default configuration with `gopls` and `go list` using the
same Go environment as the baseline:

```sh
python3 crosscheck.py --root "$src" --baseline "$out/native.json" --gopls gopls \
  > "$out/crosscheck.json"
```

The import check reports differences for each package and scope. An external
test package's import of its own package collapses to a self-pair and is
excluded from this package dependency comparison. The
`gopls` records contain definitions, implementation lookups and production
call hierarchies for manual review. Its call hierarchy covers static calls.

## Graph collection and scoring on m99

Use a fresh, **Git-less** committed-source export for each tree and tool.
Keep staging, homes and output outside the checkout and disable network
access during analysis. Running CodeGraph on a Git-less export avoids its
git-hook setup path. GitNexus `--index-only` skips agent instructions and skill
injection. Use the standalone pinned binaries, with no installer or setup
invocation. These options are present in the pinned
[CodeGraph CLI](https://github.com/colbymchenry/codegraph/blob/v1.6.4/src/bin/codegraph.ts)
and [GitNexus CLI](https://github.com/abhigyanpatwari/GitNexus/blob/v1.6.12/gitnexus/src/cli/index.ts).

From `research/tools/_go`, set `cg` and `gn` to absolute executable paths,
`cg_root` and `gn_root` to separate absolute staging paths containing the same
source, and `workers` to the worker allocation. Use an absolute `out`
directory with `native.json` from that source and manifest. Retain the index
logs and exit codes. A second cold run uses fresh copies and homes.

```sh
mkdir -p "$out/cg-home" "$out/gn-home"
(
  export HOME="$out/cg-home" XDG_CONFIG_HOME="$out/cg-home/config"
  export XDG_DATA_HOME="$out/cg-home/data" XDG_CACHE_HOME="$out/cg-home/cache"
  export CODEGRAPH_TELEMETRY=0 DO_NOT_TRACK=1 NO_COLOR=1
  set -x
  time "$cg" init --yes --local-only "$cg_root"
) > "$out/codegraph-index.log" 2>&1
printf '%s\n' "$?" > "$out/codegraph-index.exit"
(
  export HOME="$out/gn-home" GITNEXUS_HOME="$out/gn-home" XDG_CONFIG_HOME="$out/gn-home/config"
  export XDG_DATA_HOME="$out/gn-home/data" XDG_CACHE_HOME="$out/gn-home/cache"
  export DO_NOT_TRACK=1 NO_COLOR=1
  set -x
  time "$gn" analyze "$gn_root" --skip-git --index-only --skip-fts --name r1-c154 --workers "$workers"
) > "$out/gitnexus-index.log" 2>&1
printf '%s\n' "$?" > "$out/gitnexus-index.exit"

python3 collect.py codegraph --binary "$cg" --root "$cg_root" --home "$out/cg-home" \
  --native "$out/native.json" > "$out/codegraph.json"
python3 collect.py gitnexus --binary "$gn" --root "$gn_root" --home "$out/gn-home" \
  --repo r1-c154 --native "$out/native.json" > "$out/gitnexus.json"
python3 score.py "$out/native.json" "$out/codegraph.json" > "$out/codegraph-score.json"
python3 score.py "$out/native.json" "$out/gitnexus.json" > "$out/gitnexus-score.json"
```

Review index outcomes before interpreting query results. CodeGraph G1 reads
SQLite `calls` edges at the use line and requires a single syntactic call on
that line. Its precision is limited to line-level evidence at the use.
GitNexus G1 is unsupported by the relation projection used here. CodeGraph
uses the CLI for G2 and G3 and SQLite for G4. GitNexus uses Cypher for G2 to
G4. Nodes are matched by exact file, line and name without line tolerances.
An unresolved declaration within an active file stays visible as a graph
coordinate. For G4, imports whose endpoints resolve to active files collapse
to package pairs. Graph edges from inactive or different-scope files and
unmappable destinations are retained in collection diagnostics. The
collector preserves commands, raw tool responses, timings and partial rows.
These raw records can include host paths and unpublished source details.

Score reports keep coverage and status counts for every frozen query, and
compute set precision and recall conditional on both answers being complete.
End-to-end recall includes the native expected items on unanswered queries.
Missing, unsupported, ambiguous, failed and truncated queries remain visible.
An empty successful graph response means the index returned no rows. Inspect
scope, index completeness and sampled native evidence before drawing any
conclusion about absence. Same-name extras and omissions are shown separately.
G3 scores named types, with pointer-only evidence retained in native answers.
