# R1-C152 — literal `getattr` calls

[Gap](../../../gaps/literal_getattr_calls_2026-12-05.md) ·
[Design and acceptance criteria](../../../docs/design/literal_getattr_calls.md) ·
[Replay driver](replay.py).

The amended candidate was tested against the published `codmap 0.0.53` wheel on
m99 with Python 3.12.16. The exact patch against
`d24a19a0b3e5c13e3cd8a3b4bb5a11db328a325c` had SHA-256
`fbe1066738f349922bc4130cba4404499d437b16e7934bc06c97f072acfc5913`.

## Synthetic replay

The fixture exercised an inline constructor and a once-assigned local receiver.
Both calls executed in Python. The baseline had neither call edge to
`Active._dispatch`. The candidate emitted the two inferred `literal-getattr`
edges on fast and deep and recorded the positional and keyword arguments of
both outer calls. `Spare._dispatch` stayed in `dead-code high`. Runtime controls
exercised replacement through an alias and through an argument passed to a
helper. The candidate kept the original class methods out of those call sites.

Independent MCP STDIO sessions on fresh fast and deep graphs reported both
callers with answer format 13 and current currency. The exact-only query kept
zero of those callers. Fast output was byte-stable. Incremental builds retained
the route through an unrelated edit, retargeted it after a change, and dropped
it after removal. Repeated deep builds preserved one edge for the remaining
call. [Synthetic output](results/synthetic.json).

## Public comparison

Fast core builds of [`Textualize/rich` at `6ac483c`](https://github.com/Textualize/rich/tree/6ac483cbea39cab124dfd3483bba70ffafb71050)
produced the same 1018 resolved call pairs on 0.0.53 and the candidate. No
`literal-getattr` pairs appeared in this snapshot. This is a compatibility
check on that tree. [Public replay output](results/corpus.json).

The targeted suite passed 107 tests. The replay driver takes the candidate
checkout path and uses the installed 0.0.53 from its own Python environment for
the baseline. To repeat the comparative build, pass `--public-checkout` with the
pinned `rich` checkout.

## Full suite and architecture

The full suite passed **1592 tests with 3 skips** in 293.03 seconds. The skips
were for the optional `ccc`, `readtags`, and `scip` CLIs. A fresh repo-scoped graph
passed `codemap check --require-contract --require-current` for all 13 layer rules
and `no_cycles`. The [change-set review](results/change-set-review.md) records the
affected core and test paths.

The live m99 registry showed 0/64 occupied before launch. Codex accepted the
request to `tgsh`, and the journal had no separate acknowledgment at launch.
The run took `codemap.r1c152.2` through the shared
allocator with CPU affinity 0,1. The journal recorded START at 11:10:55 and END
at 11:17:18 Asia/Novosibirsk on 2026-12-05, exit 0. The allocator released the slot
and reported 0/64 occupied after completion.
