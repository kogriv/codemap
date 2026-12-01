# Design — absolute imports of a package sharing its repository directory name

**Status:** accepted 2026-12-01, release 0.0.53. **Backlog:** R1-C97.
**Gap:** [same_named_root_package](../../gaps/same_named_root_package_2026-12-01.md).
**Predecessor:** [R1-C94](root_builds.md). **User docs:** [flat layouts](../flat-layout.md).
**Evidence:** [acceptance replay, corpus and change-set review](../../research/bench/r1c97/RESULTS.md).

## Resolution

In the original design, apply the additional interpretation only when the target is a directory without `__init__.py` and
the graph contains a direct same-named regular Python package with a source-backed `__init__.py`.
Use the discovered module and member ids. Keep canonical ids, `contains` edges, file paths and the
target name. An absolute import `parcel.models.engine` can refer to `parcel.parcel.models.engine`
in the graph of the outer `parcel/`, since the root layout makes the inner package importable
under the source name `parcel`. Preserve the source member suffix for an actual member import.

- An existing concrete target at the original spelling is also evidence. If both interpretations
  reach distinct viable targets, record the source module, literal qualified target and both candidate
  graph ids in stable order. Suppress the ambiguous dependency and alias for that statement. An
  independent unambiguous statement can still reach either candidate. A containing-module fallback
  to the outer namespace alone does not count as evidence for a collision.
- Source-relative imports keep their existing anchor, including package-level, function-local and
  type-checking imports. Preserve the origin through the existing import collection or read it from
  the source binding where needed. A literal `parcel.parcel.…` with a single viable interpretation
  keeps its canonical target. No suffix guessing or import of target code.
- For an inferred `imports` or `export` edge, reuse `extras.resolution = "flat"` as the existing
  source-layout inference marker. Keep normal scope rules. Reuse the decision where direct static call
  or reference resolution follows the same import binding. Do not treat the original spelling as
  an internal target after rejecting that binding as ambiguous. Jedi answers need graph evidence or
  the original binding to resolve this case. General type inference and external import paths are
  outside the task.
- Keep the warning in optional artifact provenance under `inputs` and render it via the existing
  build and `stats` diagnostic convention. Omit the field for unaffected graphs and make it safe to
  read older graphs. Keep schema 0.13 and answer format 13. Rebuild the structural decision after an
  add or remove. If a changed decision can affect spliced behavior, invalidate its source module,
  including when a second candidate enters and the new structural edge disappears.

## Preregistered acceptance

| ID | Check |
| --- | --- |
| A1 | Same-name synthetic fixture on Python 3.12. On the released baseline, the outer build misses the precise `imports` edge. On the candidate, outer and inner builds agree on the unambiguous import endpoints within the inner package after removing the extra outer id prefix. The direct `ship()` call and its export resolve to the actual node. Verify fast and deep, comparing the specific deep facts. Cover a root-level importer, package `__init__.py` and a nested importer. |
| A2 | With a real outer `models/engine.py` as well as an inner one, an absolute import able to reach both has no asserted edge for that statement, and records the two candidates in CLI build and graph `stats`. An explicitly relative import to the inner module in another source still resolves. Include existing canonical absolute spelling where it is unambiguous, eager, function and type-checking scopes, and an unrelated external import. |
| A3 | Ordinary packages (including an outer directory with `__init__.py`), differently named inner packages and existing flat/namespace controls keep their prior resolution. A source fixture records whether any target module ran during codemap analysis. The marker must stay absent. |
| A4 | Add and remove a real conflicting module while keeping the importer unchanged. On the fast tier compare full and actual incremental builds on import/export facts, direct calls and ambiguity diagnostics after each transition. Show incremental affected sources where behavior is spliced. Check deterministic fast graph output for unchanged inputs. On deep, compare the affected facts without assuming byte stability. |
| A5 | Replay the public `TaoHuang13/diffusion_reward` snapshot `1333cadbc885547532b978ac22af9ac9c81c6c18` under the exact basename, from the published 0.0.52 and the candidate. Count the same internal absolute import pairs whose importing file and exact expected destination module both exist. Derive expected targets from source and file paths. Report counts for both builds, the package-only comparator, and any residuals or scope differences from historical 0/27. Acceptance requires every unambiguous pair in the scoped same-name layout to reach the exact module, with genuinely ambiguous pairs reported separately. |
| A6 | Run targeted and full tests plus a current strict architecture check and Codemap review on the exact candidate. Keep a reproducible record of baseline, candidate and observed results. Use the allocated m99 slot for full checks and corpus work. |

## Amendment after the first corpus replay, before changing the implementation

The first candidate passed the regular-package synthetic replay on both tiers and left the
public root result at 1/25, equal to 0.0.52 in the file-backed, absolute-import counter. The
package-only comparator reached 6/6 in-package pairs. The pinned checkout has no
`diffusion_reward/__init__.py`. It uses a same-named namespace directory below the repository
root, with source-backed subpackages such as `diffusion_reward/envs`. The original gate requires
a regular inner package, so it never examines these bindings.

Apply the same decision to an inner namespace directory when it is a discovered direct child of
the namespace target and the graph contains Python module source under that exact directory.
Keep the requirement for a concrete module operand or known namespace module. Retain the
ambiguity rule, source-relative origin and stable IDs. Include a same-named namespace synthetic
control, with a matching target, an absent dotted target and a conflicting target. Check addition
and removal transitions as in A4. Preserve differently named and regular-outer controls. Replay
the exact same file-backed corpus counter with the new candidate. The historical 0/27 and current
1/25 use different counters and are separately reported.

## Reconciliation

A1–A4 held for the regular and, where applicable, the amended namespace layout. CLI build and
MCP `stats` reported stable candidates and the fast graph was byte-stable. Full and actual
incremental builds agreed on the affected facts when a conflict appeared and disappeared on both
tiers. A5 reached 25/25 at the public repository root and 6/6 in the package-only comparator.
The root's module IDs and paths were identical across baseline and candidate. A6 passed on the
exact candidate with 150 targeted passes, 1586 full-suite passes, three optional CLI skips and a
current strict architecture verdict. The [evidence](../../research/bench/r1c97/RESULTS.md) records
the resource slot, patch digest and change-set review.
