# Design — measure calls from provably unreachable statements

**Status:** preregistered and measured on 2026-12-05. **Backlog:** R1-C153.
**Gap:** [unreachable_call_sites](../../gaps/unreachable_call_sites_2026-12-05.md).

## Statements and scope

The first candidate rule recognizes the tail of a statement list after an
unconditional `return` in that list, and the body of an `if False` with an AST
Boolean literal. The exploratory extension recognizes the tail after an `if`
whose two explicit branches each encounter a direct `return` or `raise` in
their own statement list. The measurement records the effect with the first
rule and with the extension. Keep ordinary dynamic conditions and preserve
statement-list boundaries, including for `try` and `finally`. Calls in nested
lexical scopes, lambdas and generator expressions stay outside the instrumented
statement coverage. Treat the absence of a proof as unknown.

## Measurement

Use the 0.0.54 wheel verified from PyPI, Python 3.12, and the same two public
core packages pinned in R1-C132. Use the fast tier on the public snapshots.

| Package | Exact source revision |
| --- | --- |
| `rich` | `Textualize/rich` at `6ac483cbea39cab124dfd3483bba70ffafb71050` |
| `click` | `pallets/click`, `src/click`, at `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` |

Trace resolved call sites of graph-owned function bodies through the normal
behavioral resolver. Record source, target, file, line, route and statement
evidence. The trace must preserve the baseline graph on the deterministic
fast tier. A call handled by a different path, a nested body, or an owner with
multiple definitions can leave attribution incomplete. Remove a call edge
from an in-memory copy only when there is one eligible behavioral edge for the
pair and its complete `callsites` count matches the trace, with all sites
proved unreachable under the selected rule. Calls from other passes and pairs
with any live site remain present. A traced but incompletely attributed pair
cannot support removal.

Run the published `Query` on the original and copied graph. Count dead sites,
eligible pairs, mixed and incomplete pairs, and changes to high-confidence
private candidates. Compare `callers` and `impact` at depth 2 for the targets,
and forward `flows` at depth 5 for the callers of removed edges. The affected
functions serve as query seeds. Use source snippets from the pinned public
revision to review each affected pair. Report the scope of any zero result and
the observed denominator. This experiment evaluates a proposed change to call
reachability. Production extraction and answer contracts retain their current
behavior during the experiment.

## Preregistered acceptance

| ID | Check |
| --- | --- |
| U1 | A synthetic runtime control establishes the taken paths. Fast and deep graphs on 0.0.54 contain the calls after `return`, inside `if False`, and after a two-branch exit. The first-rule simulation removes the first two pairs. The extension adds the third removal. |
| U2 | The reachable call under a dynamic condition, the live site of a mixed pair and a call in `finally` survive. A nested definition and a deferred generator body receive no outer-statement evidence. The two end-to-end graphs agree with the trace on which candidates gain `high` and which callers, impact references and forward flow edges disappear. |
| U3 | Each clean public snapshot has its exact source revision verified. An ordinary fast build and the instrumented build have identical nodes and edges. Report counts for both rule sets and the exact coordinates of every candidate pair, including mixed or incomplete pairs. |
| U4 | Record the wheel digest, artifacts, scope limits and effects on the four query surfaces. Run the measurement on m99 with a recorded shared slot. Reflect the result and the first implementation boundary in the backlog. |

## Reconciliation

U1 and U2 held on fast and deep. The first rule removed two synthetic pairs, and
the extension removed a third. The mixed, conditional, deferred and finalizer
controls retained their callers. U3 and U4 held for the exact public revisions.
The public sample had 1457 traced resolved sites and zero eligible pairs. The
[report](../../research/bench/r1c153/RESULTS.md) records the digests, raw query
deltas and slot times. An application-shaped sample can establish the practical
priority of the proposed first rule.

## Application follow-up, pinned before measurement

Use the same 0.0.54 wheel, fast extraction, traced/plain equality check, both
rule sets and synthetic controls. Choose two independently maintained Python
applications with runnable entry points based on their published releases.

| Application | Role and release | Exact source revision | Graph input |
| --- | --- | --- | --- |
| ChangeDetection.io | Self-hosted web service, `0.71.1` | `e193e7d75c28651065bac40070994009e6d26f0e` | `changedetectionio`, excluding its `tests` and `example_plugins` directories |
| HTTPie CLI | Command-line HTTP client, `3.2.4` | `2105caa49bae87c5809c274e407619a0de2639d1` | `httpie` |

Materialize the stated scope with clean sparse checkouts at the exact commits.
Report complete and mixed pairs and inspect the pinned source for each proposed
removal. A production call-site error that changes one of the four query surfaces
supports the narrow rule. A zero result records coverage and leaves the task open.

The follow-up passed the synthetic and deterministic-build controls. Every
included Python file produced a module. Neither rule changed any of the four
query surfaces on either application across 2373 traced resolved sites. The
[application results](../../research/bench/r1c153/RESULTS.md#application-follow-up)
record the scope and the low-priority recommendation.
