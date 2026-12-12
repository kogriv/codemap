# R1-C113 — Rust parent and root cycles

Plan recorded 2026-12-12 before measurements. [Gap](../../gaps/rust_module_cycles_2026-12-12.md).
The [ripgrep study](../../research/tools/_rust/README.md) remains the first observation.

## Scope

Use the published tokio-rs/bytes 1.12.1 source archive at repository revision
`76c0fbb54ed4336caf9d2311658a2f4a5627c21d` from its VCS metadata.
SHA-256 `fc652a48c352aef3ea3aed32080501cf3ef6ed5da78602a020c991775b0aff04`.
The library contains root re-exports, `crate::` uses and nested `super::`
references. Use unchanged src/ with a minimal Rust 2021 library manifest,
default std, no optional dependencies, tests or examples. This isolates the
library without pulling development dependencies. Keep comparisons at file
granularity. Record inactive-source and re-export ambiguities explicitly.
Freeze CodeGraph 1.6.4, GitNexus 1.6.12 and cargo-modules 0.27.0.

## Protocol

1. Compare the natural library and separate tiny compile-valid crates so one
   cycle cannot mask another in exit status. Pair a parent using a child with
   a child using the parent. Use both lib.rs and a nested mod.rs parent.
   Vary just the upward import between `super::` and `crate::` (including
   the parent name when nested). Include a sibling pair, a one-way control
   and qualified calls without an import. Avoid recursion. No private inputs.
2. Run cargo check and extract cargo-modules dependencies --lib --no-sysroot.
   Use only `uses` edges, map each end to the longest enclosing local module
   then to its source file. Fold inline modules. Ignore self edges. Report
   SCCs of size at least two and direct reciprocal pairs separately. Validate
   fixture truth by construction. Check natural examples against the source.
3. Isolate tool indexes. Collect CodeGraph cycles and GitNexus check --cycles
   with exit codes, parse their file sets and merge intersecting cycles.
   Compare exact, strict superset, partial, missing and unrelated components.
   Inspect indexed file imports separately to locate missing directions.
   Distinguish tool and parser failures from empty output. Repeat the truth
   and candidate queries and compare normalized answers.
4. Only attribute a difference to spelling when the matched cases differ
   and their reference edges agree. A missed positive or a false alarm
   limits use as a CI gate. Preserve earlier evidence and state the
   alternative module-level procedure if an unqualified recommendation fails.

## Acceptance

- Record revisions, tool versions, reproducible inputs, commands and normalized
  observations for the public library and controls, including CLI statuses.
- An unexpected fixture reference or inconsistent rerun blocks a conclusion
  until explained. Never infer edge recall from component overlap alone.
- Reconcile the Rust recipe and its claims with the evidence. Verify Markdown,
  JSON and MCP STDIO, the generated matrix and catalogue tests. Preserve the
  Go recipe and Python graph behaviour. No production check or review changes.
- Run measurements on m99 under a coordinated slot. No upstream submission.

## Follow-up controls specified after the first observations

The initial paired imports reached CodeGraph on both nested spellings.
GitNexus kept the return edge for nested `crate::parent` and missed it for
`super::`. Qualified calls produced no cargo-modules uses. Before drawing
conclusions, check their source-level intent with rustc MIR, keeping them out
of the import denominator. Isolate Cargo target directories per case because
identically named packages can share fresh build products.

Add two matched nested import controls with `src/parent.rs` in place of
`src/parent/mod.rs` to test layout sensitivity. Add two root controls with
grouped imports (`use super::{parent_value};` and `use crate::{parent_value};`).
Keep all other lines identical to the original controls. Report these four
exploratory cases separately from the initial five positive import cases.

## Decision, 2026-12-12

[Results and replay](../../research/tools/_rust/r1c113/RESULTS.md). Retain
CodeGraph as a signal for explicit imports. Document the missed ripgrep
component, the control results and the qualified-call limit. Apply the same
limit to layer policies relying on cargo-modules. No blanket CodeGraph
failure on `super::` or `crate::` was established. GitNexus results varied
with both path and layout. No upstream issue was submitted.
