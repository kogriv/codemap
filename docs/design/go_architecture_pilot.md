# Design — Go architecture and package impact pilot

Date: 2026-12-11. Backlog: R1-C155. [Gap](../../gaps/go_recipe_2026-12-11.md#r1-c155--архитектурный-пилот).

## D1. Inputs and existing boundary

Use the R1-C154 committed source snapshots and build configuration (linux/amd64,
default tags, CGO disabled, no Go workspace). Compare production package
dependencies and report test-only changed files separately.

| Subject | Primary snapshot | Historical change (parent → commit) |
|---|---|---|
| RePlan | `1682533c1cde19462d19ef02e6f09a56e2393ab5` | `5d7ed5b2da8e538d3ce62fabdcdb9daf115c82fd` → `94cb68adce94ee73de1b2387c24a576e55880ca2` |
| tgsh-open | `0a2938e52b599974a21754778b7c467e6b912ac1` | `93d092e8f9f871de79d54ee38412268265ffcb2a` → `0a2938e52b599974a21754778b7c467e6b912ac1` |

RePlan's pinned `docs/architecture/application-runtime.md` describes a pure
domain model and distinct storage adapters. Its code quality audit documents
that the file store depends on interfaces defined by the application.
The pilot operationalizes the first intent as an explicit proposed contract:
`internal/domain` may have no direct production import of another package
in the same module. This is a deliberately bounded interpretation. The pilot
does not assert a global layer hierarchy or treat the existing storage-to-app
edge as a violation.

The normal RePlan CI builds and tests the project, uses go vet and golangci-lint,
and runs smoke tests. The pinned lint configuration has no import-boundary
rule. Compare the candidate failure against the ordinary Go compiler and test
gate. For tgsh-open, run with no architecture contract. Its inventory data
contract is separate from import policy.

## D2. Pilot interface and provenance

Implement a standalone research prototype under `research/tools/_go_arch/`.
Use `go list -json -mod=readonly ./...` for active files and production package
edges. Restrict endpoints to the main module. Use Go's import parser for
source file and line evidence on a matching direct edge. Report the build
configuration. Inactive files and test-only import edges are outside the
production contract. Fail on incomplete package loading or unmappable
production edges that affect a verdict. Missing policy yields an explicit
status and leaves package impact usable. Policy matches exact packages or
component-boundary prefixes and is supplied externally.

For review, consume a Git name-status diff or a deterministic equivalent
manifest. Map changed Go files to active packages using both snapshots.
List test-only and out-of-scope paths separately. Reverse-walk each graph
independently, then combine the results, so an old edge and a new edge
cannot manufacture a path that existed in neither snapshot. Report the
changed packages, direct dependents, transitive dependents, and supporting
chain or distance. Keep report ordering deterministic.

## D3. Experiments

1. RePlan clean snapshot. Run the contract and collect module-local production
   package and edge counts. Confirm the storage adapter's existing dependency
   on the application stays valid.
2. RePlan two isolated changes. Add equivalent blank-identifier references
   from the domain to a standard-library string helper (allowed) and the
   existing YAML rendering adapter (forbidden by the proposed contract).
   The latter uses a leaf in the production graph, so Go compilation can
   succeed. Re-run the Go test gate on the clean and forbidden copies.
   The forbidden report must cite the exact import location. Its review
   should identify the domain as the seed, the app and file store as
   dependents, and the CLI where reachable. It should leave unrelated
   packages out. A change to the small display helper is the real-tree
   control for distance two: app and reports import it directly, while
   the CLI and file store reach it through other packages.
3. Use a standalone fixture to check inactive build-tagged imports,
   production versus test-only paths, a removed source file, and a chain
   that would only exist if old and new graph edges were mixed.
4. Review the two historical diffs. The RePlan change has an application
   production change and a CLI test-only path. The tgsh-open production
   change seeds the inventory database package; the CLI consumes that
   package. Cross-check both reverse closures with a separate walk of
   native Go package metadata. Verify no-contract mode on tgsh-open, with
   matching impact even without a contract.

Use copies under the shared m99 slot. The original source worktrees stay
read-only. Keep raw from unpublished input revisions in the lab workspace.

## Acceptance and product gate

| ID | Check |
|---|---|
| E1 | Record exact revisions, build context and scope. On clean RePlan and the allowed mutation the contract passes. The forbidden mutation produces exactly one violation with rule, module-relative file, import path and line. |
| E2 | The native Go gate accepts the same forbidden source change, so the pilot demonstrates a difference from compiler and ordinary test behavior. Record the Go version and checks actually run. |
| E3 | Both historical reviews and the planted RePlan change agree with the independent reverse walk. Test-only changes and removed files keep their documented meanings. An inactive tag and a synthetic mixed-snapshot path produce no false production finding. |
| E4 | The tgsh-open baseline reports no configured policy and a usable review. Repeated normalized outputs are identical. Incomplete Go metadata and invalid policy fail visibly. |
| E5 | Report latency, limits, and reusable inputs. Advance a proposal for a Codemap integration only if E1–E4 hold and the output gives a concrete CI or diff-review benefit. Record what still needs broader validation. |
