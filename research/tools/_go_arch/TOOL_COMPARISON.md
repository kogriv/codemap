# Go tools — import contract and change review

Follow-up to [R1-C155](RESULTS.md). Use its [pinned revisions and scope](../../../docs/design/go_architecture_pilot.md).
The result is evidence for the Go recipe and a decision about product scope.

## What to compare

- **RePlan import contract.** Run depguard 2.2.1 from RePlan's pinned
  golangci-lint 2.13.2 and go-arch-lint 1.19.3. Apply the same domain-to-local-packages
  policy to the clean tree, the allowed standard-library import, and the
  forbidden YAML renderer import. Add a test-only source file and a
  Linux-inactive tagged source file with that forbidden import to detect
  gaps in production-build scoping. Capture version, config, exit code,
  diagnostic location, and elapsed time. Classify load/config failures
  separately from policy failures.
- **Historical review.** Reconstruct the two original Git commit pairs on
  m99 and verify their tree IDs and diff against the previous study. Run
  GitNexus 1.6.12 `detect_changes` through its documented CLI and MCP
  interface against the base SHA. Keep full changed symbols, flows,
  diagnostics, and evidence of output caps. Check the head graph's Go
  package import edges as a separate projection with native Go package
  metadata as ground truth. Distinguish tool-provided flow or symbol hits
  from a package dependency closure computed by the comparison harness.
- **Controls.** Run a no-change GitNexus query on each indexed head. Compare
  repeat counts and status. Retain raw terminal results in the lab
  workspace and report aggregate findings for the unpublished RePlan
  snapshot.

Run the measured phases through the shared m99 slot. Analyze source offline
in isolated copies. Use the same Linux/amd64 production build scope as the
pilot when the candidate supports it. Keep tools and prototype behavior
independently identifiable in the results.

## Decision rule

A linter earns a recommendation for CI if it passes the clean and allowed
cases and fails on the exact forbidden import. Build-scope behavior qualifies
the recommendation. A review tool earns a recommendation for each answer it
actually provides. Compare package impact against the previous native
closures for both diffs. An integration proposal requires a reproducible
user-facing gap or a workflow gain beyond the available outputs and
documented queries.

## Results on m99

The original Git tree IDs and binary diff digests matched on both projects.
The benchmark ran on Go 1.26.8, linux/amd64, with CGO disabled and a four-CPU
affinity per shared slot. Source analysis ran with networking disabled. The
[aggregate JSON](results/tool_comparison.json) records exact outcomes and
timings. Raw results from the unpublished RePlan revision stay in the lab
workspace.

### Import policy

| RePlan case | depguard | go-arch-lint |
|---|---|---|
| Clean tree | Pass | Pass |
| Allowed standard-library import | Pass | Pass |
| Forbidden production import | One diagnostic, line 3 | One diagnostic, line 3 |
| Forbidden import in an external test package | Pass | Pass |
| Forbidden import in an inactive tagged file | Pass | One diagnostic, line 5 |

Enabling the custom build tag caused depguard to report the tagged import
on line 5. go-arch-lint used direct import rules (`deepScan: false`) and
excluded test files through its config. The tested go-arch-lint command
also inspected the Linux-inactive tagged file. This is a material mismatch
for an active-build policy and potentially useful for a policy that covers
every variant in source. The tool initially rejected the empty allow-list
shape. Setting `anyVendorDeps: true` for the domain matches the intended
rule and removed the configuration warning. The table uses the verified
configuration. On these runs, depguard took 0.43–0.71 s per case and
go-arch-lint 0.46–0.48 s.

The exact configs are [depguard.yml](depguard.yml) and
[go-arch-lint.yml](go-arch-lint.yml). On each copy, run
`golangci-lint run --config /path/to/depguard.yml ./...` and
`go-arch-lint check --json --arch-file /path/to/go-arch-lint.yml`.
The inactive control is the same forbidden import with
`//go:build codemap_pilot_inactive`. Its counterpart as an external test is
the same import in `codemap_pilot_test.go`, package `domain_test`.

### Diff review

| Diff | Changed files | GitNexus changed symbols | GitNexus affected flows | Local production import pairs from graph |
|---|---:|---:|---:|---:|
| RePlan | 7 | 6 | 4 | 14/14 |
| tgsh-open | 5 | 24 | 6 | 6/6 |

The CLI and a live MCP server agreed on these counts. The MCP payloads
were identical when repeated and both no-change controls returned zero
symbols and flows. GitNexus provided changed symbols and affected flows
directly. The lab separately queried `IMPORTS` via Cypher, projected the
edges onto the active Go package list and walked reverse imports. That
reproduced the exact prior package scopes on both diffs. The native
production import edges were identical in base and head on each sampled
diff. This checks the projection on these histories. R1-C155's synthetic
mixed-snapshot case covers a different property.

| Tree | First GitNexus index | CLI review with index loaded from disk | MCP tool call, first / repeat |
|---|---:|---:|---:|
| RePlan | 41.61 s | 0.68 s | 0.482 s / 0.080 s |
| tgsh-open | 14.08 s | 0.68 s | 0.294 s / 0.045 s |

Indexing used `gitnexus analyze --index-only --skip-fts --workers 4`,
without embeddings and with a 1 GiB LadybugDB pool. Review used
`gitnexus detect-changes --scope compare --base-ref <base>`. The MCP
query used `detect_changes` with `scope=compare` and the same base. The
no-change query used the head commit as its comparison base. The MCP
timings exclude server initialization. RePlan indexing reported flow
analysis budget and candidate-cap warnings. Flow counts are the tool's
output under those limits. The import test and flow output therefore
carry separate evidence.

## Product decision

- Recommend **depguard** for RePlan's production import rule. The current
  CI already uses golangci-lint, and both build-tag controls behaved as
  intended. Record go-arch-lint as a measured alternative for explicit
  component rules with the observed source-scope caveat.
- Recommend **GitNexus** where a Go project wants changed symbols and
  affected execution flows. For package impact, describe the separate
  import projection and its Go build scope. `go list` remains the direct
  package-reference baseline and is sufficient input for a reverse walk.
- Surface these results through the Go recipe. The two comparisons show
  no coverage gap that calls for a native Go `check` or `review`
  integration now. Retain the prototype as a reference and revisit a
  package-review integration if a recurring workflow needs reproducible
  package chains from both build configurations in one command.
