# R1-C131 — repeat evidence after the PageRank changes

Recorded 2026-12-12 before the follow-up measurements. [Gap](../../../gaps/rank_pack_cost_2026-11-24.md)
and [original thresholds](DESIGN.md#predictions-and-decision-thresholds).

[Results and decision](TRAFFIC-RESULTS.md).

## T1. Real inputs

Keep the [original scope](DESIGN.md#protocol) of one Codemap conversation
and the Codemap workspace's recent Claude Code log. Freeze the inputs before
this study's probes. Extract only anonymous event classes and equality
tokens locally. No prompts, code, arguments, timestamps, account or session
identifiers go to the measurement host. Publish aggregate counts only.
Exclude other workspaces, command strings, tool descriptions and results.

Separate direct MCP tool requests from literal nested calls inside Codex
wrappers. Count candidate wrappers separately from proven invocations.
Dynamic code, aliases and generated calls may be invisible. Do not execute
wrapper input. Only direct requests with usable arguments can supply a
key, and budgets do not change ranks. The same submitted seeds can resolve
differently after reload. Without a verified snapshot and successful result,
request repetition cannot establish a cache hit. Standalone CLI processes
and direct Python usage are outside this resident MCP sample.

Report the denominator and coverage limits. Treat fewer than 100 successful
requests with known snapshot boundaries across at least three independent
session windows as insufficient for a product decision. This minimum is a
screen for sparse evidence, not a statistical guarantee. In particular,
an empty sample gives no repeat-rate estimate.

## T2. Current release counterfactual

Reuse the exact [R1-C150/151 graph](compare_pack.py) of pytest/deep and
the published 0.0.55 wheel on Python 3.12. Record both hashes. Benchmark
direct `build_pack` on a resident Query. Use the existing 24-request
synthetic streams with 24, 12 and 3 distinct keys plus a one-key stream.
Alternate the budget on each key's successive uses. The old formula kept
the same budget for odd stream widths. Run each stream twice, reversing strategy
order. Start each strategy with an empty cache. Show median and nearest-rank
P95 per pass and count hits. At 24 requests the second slowest sets P95.
Report cold cost on 12 fresh queries and retained Python allocations at
1, 8 and 32 rank entries separately from latency.

The research-only LRU wraps `_rank_on` for one Query, root and edge policy.
It keys on direction and resolved seed IDs, returns caller-owned scores and
retains no projection. It still pays for projection, resolution, reachability
and rendering. Verify full output equality, refusal, distinct directions,
global and seeded requests, mutation isolation, new snapshot and key scope.
Reject the experiment if the measured cache misses the seeded path.

## T3. Decision

Keep the 20% or 50 ms P95 improvement, 10% median cold overhead and
16 MiB retention thresholds. Require the P95 gain in both passes on the
same workload. Synthetic reuse cannot meet T1. Without representative
traffic, defer a product cache and specify what would reopen the question.
No automatic telemetry or changes to the public API. The research harness
is delegated to pde on k99. Run analysis and timings in live m99 slots
coordinated with tgsh, with at most two pinned logical CPUs.
