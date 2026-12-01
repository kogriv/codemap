# R1-C97 — same-name imports in repository-root builds

[Gap](../../../gaps/same_named_root_package_2026-12-01.md) ·
[Design and acceptance criteria](../../../docs/design/same_named_root_package.md) ·
[Replay driver](replay.py).

The synthetic replay verified the same outer directory and inner package name on both tiers,
with an ordinary or namespace inner package. The published 0.0.52 outer build produced
`parcel.parcel.start → parcel`. The candidate produced
`parcel.parcel.start → parcel.parcel.models.engine`, matching the package-only build after ID
normalization. Exports and the direct call reached the `ship` definition. Fast output was
byte-stable. Adding a second destination removed the ambiguous dependency, alias and direct
call in both full and incremental builds. The relative import stayed anchored. Removing the
conflict restored the same edges through an actual incremental splice. The synthetic source
execution marker stayed absent. An independent MCP STDIO session per fast layout reported both
candidates through `stats` with current currency and answer format 13.
[Synthetic output](results/synthetic.json).

The public source at `TaoHuang13/diffusion_reward` commit
`1333cadbc885547532b978ac22af9ac9c81c6c18` has a same-name inner namespace directory. The first
candidate passed the regular-package synthetic replay and reached 1/25 exact pairs on the
public root, as did 0.0.52. The design amendment added support for an inner namespace backed
by discovered Python modules. The scope of this counter is unique pairs of a source file and
an expected file-backed module from an absolute package import. The historical 0/27 from
R1-C94 came from a different counter. Root module IDs and paths were identical across the
current baseline and candidate.

| Public build | Exact pairs |
| --- | ---: |
| Published 0.0.52, repository root | 1/25 |
| Final candidate, repository root | 25/25 |
| Final candidate, inner package only | 6/6 in-package |

There were zero competing targets in the public sample. The other 19 pairs start in scripts
outside the inner package, so the package-only build does not cover them.
[Public replay output](results/corpus.json).

Run the driver from a Python environment with the published `codmap[mcp]==0.0.52` installed.
Pass the candidate checkout as the first argument. Run again with `--public-checkout` and
an exact checkout from `https://github.com/TaoHuang13/diffusion_reward`, named `diffusion_reward`.
The baseline subprocesses load the installed wheel and the candidate subprocesses load the
source checkout.

The implementation was delegated to Codex `pde` on k99. The final patch against
`f0c8ae19bb5f56ca882abc8026a3705fd946253a` had SHA-256
`64f764e39091c3f077073ee30e329b7f1b954e5e5fcb540b5e70bca0a543398f`.
The targeted suite passed 150 tests in the `codemap.r1c97.2` slot on m99 with
Python 3.12.16 and affinity to CPU 0 and 1.

The full suite passed with **1586 passed and 3 skipped** in 286.45 s. The skips were for
the optional `ccc`, `readtags` and `scip` CLIs. The strict current-graph architecture
check passed for the 13 layers and `no_cycles`. The
[change-set review](results/change-set-review.md) records affected core and test paths.
The final slot ran from 11:53:47 to 12:00:13 Asia/Novosibirsk on 2026-12-01,
exited 0 and was released. The k99 development environment reproduced two pre-existing
deep parity failures on the untouched base. Both tests passed on m99 in the targeted
and full runs of the candidate.
