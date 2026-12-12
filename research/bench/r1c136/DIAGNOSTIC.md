# R1-C136 — is a third dispatch candidate justified?

Plan recorded 2026-12-12 before replay. [Gap](../../../gaps/override_dispatch_2026-11-24.md)
· [v2 results](FOLLOWUP-RESULTS.md) · [original gates](DESIGN.md#acceptance).

[Replay results and decision](DIAGNOSTIC-RESULTS.md).

The second candidate retains 35, 23 and 36 additional explicit pairs on
Click, Rich and Jinja. Five points require 33, 62 and 74 respectively.
Even perfect filtering of v2 could only pass one tree. Test whether the
discarded pairs support a source-based distinction worth implementing.

1. Reuse the two recorded candidate deep graphs per original project.
   Verify graph and trace digests against the corresponding archived samples,
   source revisions and outcome counts. Use the same R1-C132 scorer, union
   of both traces and within-graph ablation. Stop on mismatches.
2. Partition novel pairs into retained, removed and added in v2, reporting
   explicit hits separately from confirmed, contradicted and undecided.
   Account for all remaining explicit misses, distinguishing a same-name
   static alternative from other misses. Group by method and caller,
   examine receiver evidence and source examples. Identical names alone
   do not establish inheritance. A contradiction is relative to the traces.
3. Bound the gain for any filter of v2, the union of both pools and
   selection of whole caller/method groups in that union. Compute whether
   the latter can meet both gates even with hindsight. This is an upper
   bound within the stated pool and grouping, never a deployable rule.
   Keep Werkzeug out of discovery. Its published aggregate remains a gate.
4. Propose a third implementation only with a specific static discriminator
   and enough addressable hits in two trees under the precision constraint.
   Record a separate design before coding. No project names, trace-derived
   allowlists or relaxed thresholds in a product rule. Otherwise archive
   the diagnosis, the stopping condition and what evidence would reopen it.

The [v2 V1–V4 and holdout criteria](FOLLOWUP.md#workloads-and-gates) stand.
Any new implementation needs a fresh baseline on the current release.
Diagnostics use a separate m99 job and one live CPU slot. No new extraction
or product changes are required for this stage.

## Exploratory checks after the first replay

The hindsight maximum of 82 hits on Jinja leaves eight hits of slack. The
same `self.write` dispatch from different callers has mixed outcomes. Check
whether the maximum survives tying decisions across caller groups that
have the same available receiver information and candidate set. Compare
this with tying only the groups with one candidate. Separately exclude
whole groups containing any undecided pair to measure sensitivity to
unexercised sites. These checks do not change the acceptance metrics.
