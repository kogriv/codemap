# R1-C153 — evidence from unreachable call sites

[Gap](../../../gaps/unreachable_call_sites_2026-12-05.md) ·
[Preregistered design and criteria](../../../docs/design/unreachable_call_sites.md) ·
[Measurement driver](measure.py) · [Raw output](results/measurement.json).

The measurement used the verified `codmap 0.0.54` wheel with SHA-256
`2e1a4919412dd9130a1fd57391f1280c8403a86f02d29ca5952f33ce07d13729` and Python
3.12.16 on m99. The final driver digest was
`3b62e77bda893fa2f4a672adc29241ebfb5e2a15a9e54ca11595fca8cffcd070`.
The ordinary and traced fast builds had identical nodes and edges on both
public snapshots and on the synthetic fixture.

| Target | Resolved call pairs | Traced resolved sites | Sites marked by the first rule | Removed pairs | Removed pairs with two-branch exit |
| --- | ---: | ---: | ---: | ---: | ---: |
| Synthetic fast | 7 | 8 | 3 | 2 | 3 |
| Synthetic deep | 7 | 8 | 3 | 2 | 3 |
| `rich` at `6ac483c` | 1018 | 971 | 0 | 0 | 0 |
| `click` at `cf19179` | 432 | 486 | 0 | 0 | 0 |

On the synthetic fixture, discarding the two fully attributed call pairs
restored `_after` and `_false` to `dead-code high`. Each lost the caller
`entry` and its direct impact reference. Forward flow from `entry` lost the
same two transitions. With the two-branch exit rule, `_after_branches` showed
the same changes for `branch`. The mixed pair to `_mixed` survived because
its other site can run. Both tiers also preserved the conditional call, the
call in `finally`, and the generator-body call outside the proof scope. The
runtime control observed only the conditional, mixed and finalizer actions.

The public sample traced 1457 resolved sites through the ordinary function-body
resolver. It produced zero eligible, mixed or incomplete pairs under either
rule set. There were no measured changes to `callers`, `impact`, `flows` or
`dead-code` on these two snapshots. These are counts for this extraction scope
and the two public libraries. The result supports a narrow first implementation
if an application-shaped corpus yields an actionable case.

The production graph builder was used for both original graphs. The experiment
removed edges only in a copy used for the query comparison. Reproduce in a
clean environment with `codmap[mcp]==0.0.54` installed by passing the two exact
checkout directories as `--rich` and `--click` to `measure.py`. The second run
reproduced the first figures and added explicit assertions on the retained
synthetic control pairs.

`codemap.r1c153.2` used CPU 0,1. The shared registry was free before both runs.
Record `first` ran from 11:36:25 to 11:36:41, and `verified` from 11:37:31 to
11:37:47 Asia/Novosibirsk on 2026-12-05. Both runs exited 0 and released their
slot. The request to `tgsh` and both START/END pairs are in the shared journal.

## Application follow-up

The follow-up selected two published application revisions before running the
measurements. It reused the same 0.0.54 wheel, Python 3.12.16 and unchanged
`measure.py`. The [application driver](measure_apps.py) had SHA-256
`3f326780f708a55232e59cc1d25793aa9e3a2e98d17f303d8a4bb4e7772dedaf`.
The [raw results](results/applications.json) and
[input accounting](results/application-inputs.json) are preserved.

| Application | Input Python modules | Resolved call pairs | Traced resolved sites | Removed pairs, either rule |
| --- | ---: | ---: | ---: | ---: |
| ChangeDetection.io service, [`e193e7d`](https://github.com/dgtlmoon/changedetection.io/tree/e193e7d75c28651065bac40070994009e6d26f0e) | 194 | 2012 | 2000 | 0 |
| HTTPie CLI, [`2105caa`](https://github.com/httpie/cli/tree/2105caa49bae87c5809c274e407619a0de2639d1) | 78 | 373 | 373 | 0 |

ChangeDetection.io used the `changedetectionio` package with its in-package
`tests` and `example_plugins` excluded. HTTPie used the `httpie` package.
All included Python files produced module nodes, and plain and traced fast
graphs matched. Python reported escape-sequence warnings in two service files
and both files produced module nodes. The application pass found zero eligible,
mixed or incomplete pairs in 2373 traced, resolved function-body call sites.
There was no measured change to `dead-code`, `callers`, `impact` or `flows`
on either application snapshot. The application rerun reproduced the full
JSON byte for byte, including the fast and deep synthetic controls.

Across the two libraries and two applications there are now 3830 traced
resolved sites and zero public pairs removed by either rule. These counts
apply to the selected snapshots and the instrumented resolver. The synthetic
case still establishes a correctness defect. The practical recommendation is
to keep R1-C153 in the backlog at low priority while its observed impact remains
synthetic.

To reproduce, use the revisions in the design, with sparse checkout patterns
`/changedetectionio/`, `!/changedetectionio/tests/` and
`!/changedetectionio/example_plugins/` for the service and `/httpie/` for the
CLI. Run `python -E -s -B measure_apps.py --changedetection <checkout> --httpie <checkout>`
in the verified 0.0.54 environment. The two m99 runs used the shared slot
`codemap.r1c153-apps.2`, affinity 0,1. They exited 0 at 11:50:00 and 11:51:11
Asia/Novosibirsk on 2026-12-05. Both START/END pairs are in the shared journal.
