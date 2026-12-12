# R1-C136 — why receiver filtering stalled

**Decision, 2026-12-12.** Defer a third implementation. The recorded
receiver evidence cannot support the required gains by accepting or
rejecting whole sets of overrides. Reopen for new evidence that separates
targets within a set or distinguishes callers with the same receiver.
The [plan](DIAGNOSTIC.md), [scorer](../r1c132/compare.py) and
[acceptance criteria](FOLLOWUP.md#workloads-and-gates) are unchanged.

## What changed between attempts

The unit is a distinct caller–target pair absent from the graph with
`override` routes removed. The two ablations matched pair for pair, including
precision judgments. The explicit runtime pairs also matched. Each cell below
contains confirmed / contradicted / undecided counts. All novel confirmations
were explicit hits on these three trees. A contradiction describes the
observed tests. A different workload may exercise the target.

| Tree | Retained by v2 | Removed by v2 | Added by v2 |
| --- | ---: | ---: | ---: |
| Click | 35 / 10 / 2 | 25 / 18 / 0 | 0 / 0 / 0 |
| Rich | 22 / 7 / 3 | 10 / 2 / 0 | 1 / 0 / 0 |
| Jinja | 36 / 47 / 6 | 96 / 265 / 58 | 0 / 0 / 0 |

The [v2 table](FOLLOWUP-RESULTS.md) now includes two omitted undecided
pairs in Jinja's total. The archived records and gate decisions stand.

| Remaining v2 explicit misses | Removed v1 hits | Other static target with the same terminal name | All others | Total |
| --- | ---: | ---: | ---: | ---: |
| Click | 25 | 3 | 110 | 138 |
| Rich | 10 | 10 | 179 | 199 |
| Jinja | 96 | 4 | 454 | 554 |

The columns are disjoint, with removed hits classified first. Matching
names alone do not prove virtual dispatch. Even recovering every remaining
same-name alternative on Rich in addition to the union would give 43 hits
against a requirement of 62.

## How much could perfect selection recover?

Each maximum below assumes knowledge of the trace outcomes, allowing the
best possible selection for each tree independently. It preserves the
three-point limit on decided precision loss. The gain must reach five
percentage points on two of the three original trees.

| Additional explicit hits | Click / 646 | Rich / 1240 | Jinja / 1476 |
| --- | ---: | ---: | ---: |
| Required | 33 | 62 | 74 |
| Select individual v2 pairs | 35 | 23 | 36 |
| Select individual pairs from either attempt | 60 | 33 | 132 |
| Select whole caller and method groups from the union | 60 | 33 | 82 |
| Tie groups with identical evidence and a single candidate | 60 | 33 | 66 |
| Tie all groups with identical evidence and candidate sets | 60 | 33 | 56 |
| Separate sensitivity check, whole groups with all outcomes decided | 60 | 33 | 72 |

The first three selection rules follow the plan. The last three explore
the gap between the hindsight bound and what the resolver actually sees.
All group rules start from the union. One group contains every novel target
for one caller and terminal method name, potentially across several sites.
The evidence key collects distinct v2 original targets, resolution routes,
receiver bounds, inference flags and sets of concrete classes. Ties require
equal candidate sets too. Position and repetition do not affect that key.
All 43, 18 and 102 groups respectively had receiver evidence. The sensitivity
check drops groups containing undecided pairs without tying any groups.

### Why the distinction matters

- **Click.** The cap of three additional implementations drops all 12
  confirmed targets of [`self.convert`](https://github.com/pallets/click/blob/cf19179e8e2fd54c601378cec9e0d21bb12b6fb1/src/click/types.py#L166).
  Click already cleared both measured thresholds in v2.
- **Rich.** [`self.render(task)`](https://github.com/Textualize/rich/blob/6ac483cbea39cab124dfd3483bba70ffafb71050/rich/progress.py#L540)
  calls an abstract method with 12 candidates. The cap drops ten hits and
  two contradictions. The new [pager call](https://github.com/Textualize/rich/blob/6ac483cbea39cab124dfd3483bba70ffafb71050/rich/console.py#L399)
  restores one hit. Neither approach reaches enough distinct targets.
- **Jinja, wide families.** V2 dropped all 380 `as_const` pairs. In
  [the compiler](https://github.com/pallets/jinja/blob/15206881c006c79667fe5154fe80c01c65410679/src/jinja2/compiler.py#L1465)
  17 of 19 candidates were confirmed for `node.as_const`. In
  [the native generator](https://github.com/pallets/jinja/blob/15206881c006c79667fe5154fe80c01c65410679/src/jinja2/nativetypes.py#L65)
  the same bound and candidate set gave nine hits and ten contradictions.
  The remaining 18 groups with inference requested but no concrete classes
  contributed 58 hits, 237 contradictions and 47 undecided pairs.
- **Jinja, narrow families.** A single additional
  [`TrackingCodeGenerator.write`](https://github.com/pallets/jinja/blob/15206881c006c79667fe5154fe80c01c65410679/src/jinja2/meta.py#L22)
  target produced 12 hits, 29 contradictions and four undecided pairs in
  45 callers with the same `CodeGenerator` bound. Even granting perfect
  caller-specific selection to every multi-target group leaves only 66
  hits when identical singleton decisions are tied.

Changing the family cap alone cannot meet both gates on two trees. The
bound does not cover target-specific filters, additional evidence at
individual sites or new sources of candidate pairs. A useful next signal
would be a demonstrable path from concrete subclass construction to an
inherited caller, or argument flow distinguishing possible receiver types
at a polymorphic site. First show enough separable hits on two discovery
trees. Then preregister a candidate against the current release and apply
the original controls, including Werkzeug. This replay used the 0.0.50-era
graphs only and kept Werkzeug out of discovery.

## Reproduction

The [driver](diagnose.py) checks the six archived candidate graph digests,
both trace digests per tree, source revisions, package cleanliness and
recorded counts. Use the original run directories from [v1](RESULTS.md)
and [v2](FOLLOWUP-RESULTS.md) and the [R1-C132](../r1c132/RESULTS.md)
trace workspace. Each run directory contains `<tree>/candidate-deep.json`.
The trace workspace contains `<tree>/{src/,trace1.json,trace2.json}`.
Exact replay requires those inputs. The repository includes the resulting
[pair lists, misses, receiver signatures and bounds](results/diagnostic.json.gz)
for inspection without the workspaces.

```sh
python diagnose.py "$V1_RUN" "$V2_RUN" "$TRACE_HOME" --out diagnostic.json
gzip -dc results/diagnostic.json.gz | cmp - diagnostic.json
```

For baseline confirmed count C and decided count D, the allowed precision
floor is (100C − 3D)/(100D). The driver keeps the best cross-multiplied
margin over this floor for each attainable number of explicit hits as it
considers each group once. This handles confirmed and explicit counts
separately. An independent enumeration of reachable hit and contradiction
counts using exact fractions agreed on all four grouped maxima per tree.

The research driver was implemented by Codex pde on k99. Replay on m99
used one CPU in a live slot with Python 3.12.16. A second run with a fixed
hash seed produced byte-identical JSON. A modified graph copy failed the
digest check. Uncompressed SHA-256
`c085ad90ae7bb10cf77cc1521242aba6c11aaa6bbb3b9dd5345d4a417bfb972e`.
