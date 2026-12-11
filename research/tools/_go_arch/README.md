# Go architecture research pilot (R1-C155)

Standalone, standard-library-only prototype for testing Go import contracts and
package impact. Requires Go 1.24 or newer. The pilot uses Go 1.26.8.
[Design and checks](../../../docs/design/go_architecture_pilot.md) · [Results](RESULTS.md).

From the repository root, build outside the tree:

```sh
export GOCACHE=/tmp/go-arch-cache
GOMAXPROCS=2 go test -C research/tools/_go_arch ./...
GOMAXPROCS=2 go build -C research/tools/_go_arch -o /tmp/go-arch .
```

Capture each checkout separately. `--root` must name its main module directory.
Revision is an optional caller-supplied label, not a Git verification.

```sh
GOMAXPROCS=2 /tmp/go-arch snapshot --root /lab/base --revision BASE > /tmp/base.json
GOMAXPROCS=2 /tmp/go-arch snapshot --root /lab/head --revision HEAD > /tmp/head.json
# Optional build tags (sorted and deduplicated in the recorded configuration):
GOMAXPROCS=2 /tmp/go-arch snapshot --root /lab/head --tags 'feature,other' > /tmp/tagged.json
```

Snapshot runs `go list -json -mod=readonly ./...`, with optional `-tags`,
`GOWORK=off`, `CGO_ENABLED=0`, and empty `GOFLAGS`. GOOS/GOARCH inherit the
caller environment; for pilot measurements explicitly set `GOOS=linux
GOARCH=amd64`. The snapshot records the effective Go version, target, tags,
workspace/CGO settings, GOEXPERIMENT, and architecture feature settings.
The module path and configuration must match for review; root and revision
may differ. Absolute checkout paths are neither stored nor needed afterward.
`go list -m -json` identifies the module; an additional production `go list`
resolves module-prefix imports absent from the main-module package set, so
nested dependency modules are excluded rather than mistaken for local edges.

Active `GoFiles` and `CgoFiles` supply production source paths; active
`TestGoFiles` and `XTestGoFiles` supply test paths. Generated active Go source
is included. Production imports are parsed with `go/parser` and import-literal
line numbers (one-based). Every reported edge has source/import provenance.
Only direct production edges with both endpoints in the main module count.
Standard-library, external-module, inactive-file and test-only imports do not
participate in the architecture contract. With CGO disabled, CgoFiles normally
contribute no source. Incomplete loading, parser errors and unmappable local
edges fail the entire capture, even when no policy is supplied.

Supply the proposed contract externally. The lab records the RePlan policy
in [replan-policy.json](replan-policy.json):

```sh
cat > /tmp/domain-policy.json <<'JSON'
{"rules":[{"id":"domain-local","from":"internal/domain","deny":["**"]}]}
JSON
/tmp/go-arch check --snapshot /tmp/head.json --policy /tmp/domain-policy.json
/tmp/go-arch check --snapshot /tmp/head.json
```

`check` emits `pass`, `violation`, or `unconfigured`. Exit codes: 0 for pass or
no policy, 1 for policy violations, 2 for invalid/incomplete input. An explicitly
configured empty `rules` array passes; omitted/null rules are invalid. Rule IDs
must be nonempty and unique. Unknown JSON fields and trailing JSON are rejected.
Selectors in `from` and `deny` accept exact module-relative package names,
`prefix/**` (the package and component-boundary descendants), or `**` (all).
The root package is `.`; `./**` covers the whole module. No arbitrary globbing,
exceptions, transitive contracts, or inferred layer hierarchy is implemented.

Review raw Git **name-status NUL-delimited bytes**, not a line-oriented diff:

```sh
git -C /lab/head diff --name-status -z --no-ext-diff BASE HEAD -- > /tmp/change.z
/tmp/go-arch review --base /tmp/base.json --head /tmp/head.json --diff /tmp/change.z
```

A deterministic equivalent manifest can use `M\0path\0`, `A\0path\0`,
`D\0path\0`, `T\0path\0`, `R100\0old\0new\0`, or
`C100\0source\0destination\0` records, where `\0` means an actual NUL byte.
Unmerged/unknown statuses, invalid paths and truncated records fail with exit 2.
An empty manifest is valid. Renames inspect both sides; copies inspect only the
new destination. Additions use head and deletions use base. The tool does not
verify the manifest against Git or compare source content.

Changed paths map to active files on their corresponding side. A path active
in production on either applicable side is production; otherwise an active
test path is test-only; the rest are other (including inactive Go source).
Deleted source still seeds its base package. Independent multi-source reverse
BFS walks run in base and head, and their results are unioned. Each evidence
entry identifies its snapshot, minimum distance, and a deterministic shortest
chain from a changed package to a consumer. This prevents a path formed only
by mixing edges from different snapshots. Direct dependents have distance 1
in either graph; transitive dependents are remaining reachable consumers.
Changed packages are reported separately and excluded from dependent lists.
No policy is needed for review. Reports and arrays use deterministic ordering.
For independent scope verification, save `go list -json -mod=readonly ./...`
outcomes from both snapshots and provide the known production seed for each
applicable side:

```sh
python3 research/tools/_go_arch/reference.py --base /tmp/base-list.json \
  --head /tmp/head-list.json --base-seed example.test/project/domain \
  --head-seed example.test/project/domain --review /tmp/review.json
```

The synthetic unit tests cover allowed/forbidden/no-policy checks, active
source/import/line evidence, generated source, inactive tags, test imports and
test-only packages, deleted source, independent closures and shortest chains,
module boundaries, malformed metadata/configuration/policy/manifest, command
status codes and repeated snapshot equality. They load only temporary fixtures;
no corpus retrieval, production gate, or heavy tests are included.

Snapshots are research artifacts, not authenticated attestations: structural
validation cannot establish that an edited snapshot truthfully describes a
checkout. Successful outputs are portable; error diagnostics may mention local
input paths. There is no source content or dependency download bundled here.
