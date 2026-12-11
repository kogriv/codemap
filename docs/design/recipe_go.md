# Design — a measured Go recipe

Date: 2026-12-11. Backlog: R1-C154. [Gap](../../gaps/go_recipe_2026-12-11.md).

## D1. Inputs and scope

| Tree | Revision | Role |
|---|---|---|
| RePlan | `1682533c1cde19462d19ef02e6f09a56e2393ab5` | Larger application and CLI |
| tgsh-open | `0a2938e52b599974a21754778b7c467e6b912ac1` | Early-stage application and CLI |

Use the committed trees only. Record the Go and tool versions, module path, GOOS,
GOARCH, CGO, tags and test scope. Primary configuration is linux/amd64, default
tags, with production and test findings counted separately. Compare module-local Go
packages and repository-relative locations. Generated/vendor/external source is
outside the scored universe unless a separate control identifies it. Transfer
source to the owner's m99 host and keep dependency and tool caches isolated from
source copies. Run third-party indexers locally with network access disabled
during source analysis or in a verified offline environment. Publish scores and
synthetic controls. Keep findings from unpublished revisions local or anonymized.

## D2. Questions and evidence

Choose natural subjects before viewing candidate answers. Include several across
packages, a private function, a repeated method name where available, and at least
one interface use or implementation where available. Record lack of a natural
case and cover it in a small standalone module. Freeze target and expected output
identities with a package path, receiver where relevant, and relative file/line.

| Question | Native baseline and check | Score unit |
|---|---|---|
| G1. Find a definition at a use site | `gopls definition` where available, cross-check Go type information and source | Exact declaration position |
| G2. Find callers of a function or method | Typed direct calls, compare sampled `gopls call_hierarchy` and inspect discrepancies | Declaring caller and target |
| G3. Find implementations of a selected interface | `gopls implementation` where available, cross-check method sets via Go type checking, including pointer receivers | Type, keeping pointer-only findings visible |
| G4. Find direct package dependencies | `go list -json`, with test imports examined separately | Directed local package pair |

Use a fixture with same-name methods on unrelated types, an interface call, a
generic function, test-only calls, and an alternate build-tagged file. Score
interface dispatch separately: a call to an interface method resolves to the
interface declaration, while its concrete possible targets require separate evidence.
Native call hierarchy omits dynamic calls. Indexers that scan all files can
return edges outside the active build. Show those edges explicitly and never
use an unchecked empty answer as evidence that code has no callers.

Run CodeGraph and GitNexus on each tree using fixed versions and the same scope.
Record exact commands, warm/cold index time as applicable, and wall time for
queries. Derive precision and recall from normalized sets where a tool answers.
Report missing, unsupported, ambiguous, failed and truncated queries separately,
with end-to-end coverage. Keep the fixture and normalization reproducible.
On m99 obtain the shared slot after consulting tgsh, record START/END, and cap
actual concurrency to the acquired slot. Do not index or compile on HP.

## D3. What enters advise

Add a Go recipe row for each measured or documented need supported by the
evidence. Name the native baseline where it gives the usable answer. Mark a
third-party claim `measured` only for an axis actually scored on Go and link
to the report. Record observed gaps and the applicable versions. Prefer a
third-party tool only where it gives an evidence-backed workflow or coverage
gain. The recipe remains useful if neither graph tool earns a recommendation.
Architecture enforcement and PR review are R1-C155.

## Frozen natural sample

The manifests were frozen before indexing. Each tree has 22 queries (four
definition sites, the same four targets queried for production and test callers,
two interfaces in both scopes, and three packages in both import scopes).
RePlan contributes a generic call, a concrete method, a platform-selected
function and a call through an interface. tgsh-open contributes a private
function, two cross-package calls including one into the module root, and a call
through an interface. The fixture supplies the same-name and alternate tag
controls independently of the natural sample.

| Manifest | SHA-256 |
|---|---|
| RePlan | `44aa1d4267d1db6a10c1f083024c8071eeeab32258c59e829528e322ce648e4d` |
| tgsh-open | `73a7574ededde64cf1905154bdf85b7139093e70d41427c2e21ff354fbf6ea4f` |

## Acceptance before publication

| ID | Check |
|---|---|
| E1 | Both input SHAs and Go configurations are in the report. Two native runs produce identical normalized evidence for the scored scope or the report resolves the discrepancy. |
| E2 | Record natural queries on both trees before scored tools run. Check the synthetic controls for name collision, interface method, generics, tagged and test-only sources. Explain every disputed sampled truth item. |
| E3 | Run both indexers on both trees, preserving commands, versions, outcomes, counts and score denominators. A blocked or unsupported result carries the exact reason; claims for that row retain the weaker status. |
| E4 | `codemap advise --lang go` and MCP `advise(languages=["go"])` show the recipe and evidence, with Python and Rust lookups preserved. A recognized Go root selects Go via CLI `--root`. |
| E5 | The report distinguishes same-name errors from omissions and separates static calls from interface dispatch. Any recommendations state scope and limits in agent-readable terms. |
| E6 | Evidence can be regenerated with the pinned inputs and scripts. Run catalog validation and focused CLI/MCP checks. Record slot and run result. |
