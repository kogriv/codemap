# R1-C131 — repeat evidence and cost on 0.0.55

Follow-up to the [November profile](RESULTS.md) on 2026-12-12.
[Plan and decision rules](TRAFFIC.md).

**Decision.** Defer the rank cache. All three synthetic workloads with
repeats cleared the latency gate on both passes. The real sample supplied
no measurable repeat rate. Reopen with evidence of a recurring workload
and known snapshot boundaries before changing the resident server.

## T1. Observed requests

The [aggregate](results/repeat_counts.json) covers the Codemap conversation
from November 24 until the start of this follow-up on December 12 and one
Claude Code log from November 20 for the same workspace. Local filtering
reported zero malformed input rows and zero duplicate tool IDs.

| Source | Tool events | Exec wrappers | Direct pack requests | Wrappers with a literal pack call | Wrappers with another literal Codemap call |
| --- | ---: | ---: | ---: | ---: | ---: |
| Codex | 1,788 | 1,645 | 0 | 0 | 41 |
| Claude Code | 0 | 0 | 0 | 0 | 0 |

One wrapper contained the quoted tool name without a recognizable call.
It stays in `unresolved_pack`. Wrapper counts are lexical candidates.
One wrapper can mention several tools, skip a branch or use generated
code. The scanner ignores strings and comments when matching calls.
It cannot establish execution or recover all aliases. Neither source
contained a direct `rank` request. The MCP surface offers `pack`, with
ranking internal to that operation. CLI and Python callers are outside
the sample. The Claude log contributed no tool activity at all.

With zero eligible requests the repeat rate is **undefined**. No inference
about other projects follows. Even in a larger sample, equality of submitted
seeds would be only a proxy for equality of resolved IDs. A reload or a
refused request could invalidate a putative hit. The two
[synthetic controls](check_repeat_events.py) passed, including separation
of quoted references, inputs, outputs, duplicate IDs and invalid requests.

## What this measures

The [November cache](profile_rank_pack.py) intercepted `Query.rank`.
After R1-C151 the seeded branch of [build_pack](../../../codemap/serve/pack.py)
shares its projection across resolution, reachability and `_rank_on`.
Only the global branch still enters `Query.rank`. The [follow-up
prototype](repeat_cost.py) intercepts the common scoring step. An LRU entry
belongs to one Query snapshot with a fixed root and edge policy. Its key is
the direction and set of resolved seed IDs. Hits copy the scores. Neither
the projection nor the rendered pack is cached. A change to the token
budget can reuse scores while producing different output.

The experiment times direct `build_pack` requests on a resident Query.
Transport and server freshness checks are outside the timed interval.
The [archived pytest/deep graph](compare_pack.py) came from the original
0.0.49 experiment. Using the same graph isolates the current query code.
This study does not compare extractors.

## T2. Measurements

Each row contains 24 requests per strategy. P50 / P95 are wall times in
milliseconds. Pass 1 ran the baseline first and pass 2 ran the cache first.
The same rank key alternated between 1,200 and 2,000 tokens. The input key
sets differ across workloads, so compare strategies within each row.

| Keys | Hits | Pass | Uncached P50 / P95 | LRU P50 / P95 | P95 saved ms (%) |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 24 | 0 | 1 | 300.36 / 384.09 | 279.64 / 392.56 | −8.47 (−2.21%) |
| 24 | 0 | 2 | 315.82 / 405.02 | 274.16 / 397.98 | 7.05 (1.74%) |
| 12 | 12 | 1 | 299.15 / 404.10 | 58.31 / 325.84 | 78.26 (19.37%) |
| 12 | 12 | 2 | 298.26 / 402.40 | 59.69 / 351.76 | 50.64 (12.58%) |
| 3 | 21 | 1 | 337.66 / 362.48 | 27.23 / 308.25 | 54.23 (14.96%) |
| 3 | 21 | 2 | 340.10 / 367.28 | 26.60 / 313.53 | 53.75 (14.64%) |
| 1 | 23 | 1 | 339.96 / 366.42 | 22.33 / 51.56 | 314.86 (85.93%) |
| 1 | 23 | 2 | 328.25 / 371.64 | 21.21 / 46.72 | 324.93 (87.43%) |

The 12- and three-key cases passed on the 50 ms criterion alone. One
pass cleared it by only 0.64 ms. At this sample size P95 is the second
slowest observation. With only one miss it can exclude that miss entirely.
These results do not establish a general break-even hit rate.

Across 12 fresh queries per strategy, median cold cost rose from 273.83
to 283.04 ms (+3.36%, limit 10%). The traced retained rank allocations
were 0.35, 2.76 and 11.05 MiB at 1, 8 and 32 entries (limit 16 MiB).
These figures exclude the existing graph and prepared projection, and
do not estimate process RSS.

The 21 controls passed, including global and seeded hits, root and edge
policy isolation, direction changes, unresolved input, mutable results,
eviction and a changed snapshot. Full output equality held for all 192
paired stream requests and 12 paired cold requests. An independent pass
over the 452 raw records verified the sample counts, order reversal,
budgets, hit totals, medians and nearest-rank P95.

## T3. Reopening condition

Seek an approved aggregate covering at least 100 successful requests over
at least three independent windows, with snapshot boundaries. Measure
reuse within each snapshot and replay the observed key order against an
uncached control. A single hot query can make synthetic results look
attractive while most sessions get little benefit. No collection was
added to the shipped CLI, devkit or MCP server.

## Reproduction

Use the published `codmap[mcp]==0.0.55` on Python 3.12.16 and the original
graph on a dedicated two-CPU slot. The [raw JSONL](results/repeat_cost.jsonl.gz)
includes the graph and wheel SHA-256, versions, CPU affinity, per-request
measurements, controls and memory checkpoints. Run from this directory.

The harness was implemented with Codex pde on k99 at base `1ffbe52`.
Timings ran on m99 with CPUs 4 and 5. Event aggregation, the synthetic
scanner checks and result verification used one CPU in separate slots.
Uncompressed timing SHA-256
`969389a61fcebc4ea4ae02cbba494128f60443d05ad08c0f7a9559e434a47315`.

```sh
python repeat_cost.py "$GRAPH" "$WHEEL" > timings.jsonl
python -m unittest -v check_repeat_events
```

For a permitted private sample, filter each input locally. The
[extractor](repeat_events.py) emits only event types, wrapper flags and
stream-local integer labels for equal valid direct request keys. Keep the
filtered event streams private and discard them after aggregation. The
published counts alone cannot reproduce a private input.

```sh
umask 077
python repeat_events.py extract codex < "$CODEX_LOG" > "$WORK/c.jsonl"
python repeat_events.py extract claude < "$CLAUDE_LOG" > "$WORK/a.jsonl"
python repeat_events.py summarize "$WORK/c.jsonl" "$WORK/a.jsonl"
```
