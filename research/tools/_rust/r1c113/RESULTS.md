# R1-C113 — Rust file dependencies on a second library and matched crates

2026-12-12 · [Design and acceptance](../../../../docs/design/rust_module_cycles.md) ·
[Machine-readable observations](results.json) · [Earlier ripgrep results](../results/audit/cycles.json)

## Module cycles

Use CodeGraph 1.6.4 `cycles --json` as a CI signal for circular imports.
It exits 1 on cycles. The suspected systematic loss of `super::` or `crate::`
in CodeGraph did **not** reproduce here. A clean run still leaves uncertainty.
One ripgrep component was missed, and calls written entirely as qualified
paths escaped all three import-oriented checks.

For a second view, run `cargo-modules dependencies --lib --no-sysroot`.
Map the endpoints of its `uses` edges to local source files, drop self edges
and compute strongly connected components (SCCs) of at least two files.
Check the files in each component against the intended build configuration.
The native `--acyclic` flag operates at item granularity and can fail on a
type and its own method. If the policy includes calls without imports,
inspect those paths separately with a compiler-aware tool.

| Input | Reference | CodeGraph 1.6.4 | GitNexus 1.6.12 |
|---|---|---|---|
| ripgrep 15.2.0, [prior experiment](../README.md#architecture-resultsauditcyclesjson-resultsauditlayersjson) | 6 file components | 3 exact, 2 in larger components, 1 missed | 2 exact, 1 partial, 3 missed |
| bytes 1.12.1 | One component of 11 files | Exact, exit 1 | Partial, 4 shared files and 1 other, exit 1 |
| First five positive import fixtures | One pair per crate | 5/5 | 2/5 |
| Four follow-up import fixtures | One pair per crate | 4/4 | 0/4 |
| One-way import | No cycle | Exit 0 | Exit 0 |
| Four qualified-call fixtures | 4 reciprocal call dependencies across files, zero native import cycles | 4 clean exits | 4 clean exits |

The nine import positives are controlled variations of a few patterns.
Their counts describe these fixtures only. The natural library and the earlier
ripgrep workspace have separate denominators.

## Natural library

The input was the published [bytes 1.12.1 archive](https://crates.io/crates/bytes/1.12.1)
at [revision 76c0fbb](https://github.com/tokio-rs/bytes/tree/76c0fbb54ed4336caf9d2311658a2f4a5627c21d).
The runner checks its SHA-256, copies the unchanged library source and
writes a minimal manifest for the default std configuration. Cargo warned
about omitted optional feature and loom configuration names. All 15
libraries passed `cargo check --lib --offline` with isolated target directories.

| File edges | cargo-modules 0.27.0 | CodeGraph | GitNexus |
|---|---:|---:|---:|
| Directed pairs | 52 | 52 | 25 |
| Pairs shared with native uses | 52 | 50 | 18 |
| Native reciprocal pairs present in both directions | 10 | 10 | 0 |

- The root re-exports `BytesMut` in [lib.rs](https://github.com/tokio-rs/bytes/blob/76c0fbb54ed4336caf9d2311658a2f4a5627c21d/src/lib.rs#L87).
  [bytes_mut.rs](https://github.com/tokio-rs/bytes/blob/76c0fbb54ed4336caf9d2311658a2f4a5627c21d/src/bytes_mut.rs#L19)
  imports the root's `TryGetError`. CodeGraph has both directions. GitNexus
  has only the outgoing edge from the root.
- The two native pairs absent from CodeGraph point from `buf/chain.rs` and
  `buf/take.rs` to `bytes.rs`. Both `copy_to_bytes` signatures return
  `crate::Bytes`. The two additional CodeGraph edges originate in
  `serde.rs`, inactive in this build. Equal totals conceal different edges.
- GitNexus reported a component containing `buf/mod.rs` and four files
  common to the native component. Its seven additional edges all end at
  `buf/mod.rs`. Re-exports matter here. For example, the root imports
  `Buf` from `crate::buf`, and the native edge reaches the definition in
  `buf/buf_impl.rs`. The indexed imports and resolved uses measure different
  relationships. We make no inference about cycles from counts alone.

## Controlled cases

Each positive import fixture uses one function in each direction without
recursive execution. Exit 1 means the CLI reported the planted pair. Exit 0
means a completed clean check. The original cases and extensions are separate.

| Layout | Upward path | CodeGraph exit | GitNexus exit | Missing GitNexus direction |
|---|---|---:|---:|---|
| lib.rs | `super::` or `crate::` | 1 | 0 | Child to root |
| parent/mod.rs | `super::` | 1 | 0 | Child to parent |
| parent/mod.rs | `crate::parent::` | 1 | 1 | None |
| Siblings | Both use `crate::` | 1 | 1 | None |
| Follow-up parent.rs | `super::` | 1 | 0 | Both |
| Follow-up parent.rs | `crate::parent::` | 1 | 0 | Parent to child |
| Follow-up lib.rs | Braced `super::{parent_value}` or `crate::{parent_value}` | 1 | 0 | Child to root |

Changing only the upward spelling changes GitNexus's result for a nested
`mod.rs`. Moving that parent to `parent.rs` loses the downward direction
even with `crate::parent::`. These effects cannot be reduced to the prefix alone.

The four `qualified-*` controls remove both imports. The first run exposed a
limitation in our proposed reference. Rustc MIR contains `run → child_value`
and `child_value → parent_value` in all four, but cargo-modules emitted no
`uses` edges. These cases are scored separately. They illustrate a boundary
of the import analysis, without implying that all qualified types are invisible.

## Replay

Linux, Rust 1.98.1, Node 22.22.1 and Python 3.11 or later. Use an empty
scratch directory and absolute paths. Install cargo-modules 0.27.0 on PATH.
Set CG to the CodeGraph 1.6.4 executable and GN to GitNexus 1.6.12.
Set BYTES_ARCHIVE to the original bytes-1.12.1.crate file.

```sh
harness="$PWD/research/tools/_rust/r1c113"
export CG GN BYTES_ARCHIVE
cd "$(mktemp -d)"
bash "$harness/measure.sh"
python3 "$harness/collect.py" . > replay.json
cmp results.json replay.json
python3 "$harness/verify_adapter.py"
```

The two indexes are separate for each input. Two DOT exports, two cycle
queries per tool and two import reads must agree after normalization.
CodeGraph imports come from its SQLite edges. GitNexus imports come from
Cypher with row-count checks. The matching GitNexus warning about optional
full-text search is allowed because neither query uses FTS. Flow truncation
during indexing concerns execution flows. Cycle enumeration must report
`complete`. Intersecting elementary cycles are merged before comparison.

## Verification

The 11 initial inputs produced identical normalized results on fresh indexes.
All 15 final inputs agreed across both query passes. An independent NetworkX
SCC calculation on the reference and each tool's own file edges matched the
reported components and cycle exit statuses. The six adapter tests covered
malformed output, truncation, paths, counts, stderr and reference validation.

On m99, 64 catalogue tests passed. Rust overview, automatic detection on
bytes, a direct request for `rs-module-cycles` and the natural query
`rust module cycles` returned the updated advice. The CLI Markdown
included the evidence link. CLI JSON and MCP STDIO (answer format 13)
agreed on the recipe and the two need queries. Go and Python language
responses matched the 0.0.55 wheel apart from catalogue metadata.
