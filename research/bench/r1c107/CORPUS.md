# R1-C107 — source survey

The preregistered sample is eight public RepoBench repository pins. Across
385 Python files and 28 test files, the source survey found 19
registration-shaped sites, of which three took literals, and 24
invocation-shaped sites, of which zero took literals. It found zero proven
same-map pairs. Click is a separate framework comparator, with 91 Python
files, 59 test files, 34 literal registration-shaped sites and zero pairs
meeting the first implementation's criteria.

Seven repositories completed in the m99 archive pass. The
`facebookresearch/motif` archive hit the 90-second limit. The retry fetched
the same commit using `--depth=1 --filter=blob:none` and `sparse-checkout` for
`*.py`. The survey read a tar stream of the tracked Python files enumerated by
`git ls-files -z '*.py'`. All 172 Python files parsed, including 20 test files.
The initial report and retry are retained with the exact pins.

The positive literal shapes in RepoBench were a web route and two model
configuration registrations, identified at the recorded source positions.
Click uses its own command grouping and does not meet the single mapping
and direct literal invocation rule. The audited consumer workflow remains
the motivation for the narrow shape. The sample describes the pinned trees.

[Driver and interpretation](README.md) · [Original run](results/corpus.json.gz) ·
[Pinned Git retry](results/motif-retry.json).
