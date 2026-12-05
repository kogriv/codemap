# Design — calls through `getattr` with a literal member name

**Status:** accepted 2026-12-05, release 0.0.54. **Backlog:** R1-C152.
**Gap:** [literal_getattr_calls](../../gaps/literal_getattr_calls_2026-12-05.md).
**Evidence:** [acceptance results](../../research/bench/r1c152/RESULTS.md).

## Scope and graph evidence

Recognize the direct shape `getattr(receiver, "method")(*args, **kwargs)` in the
normal behavioral pass. The inner expression must call the unshadowed builtin with
two positional operands, a receiver and an identifier string literal. Start with a
receiver constructed by an ordinary internal class defined directly in the same module.
Recognize inline `Class()` and a local name assigned once as `receiver = Class()` in
straight-line code before the call. Require a unique, ordinary method defined on the
proven receiver class and a corresponding graph node. Guard visible ambiguity, including
rebinding, conditional receiver assignments, shadowed names, alternate constructors and
custom attribute lookup. Preserve existing behavior for other receivers and call forms.

Emit a `calls` edge with `resolution="literal-getattr"` and grade `inferred`. The
receiver class, member name and call are all evidenced by source. Runtime class and
attribute customization can still change their meaning. Use the outer call's arguments
and count it once. Keep the inner builtin in ordinary call-site accounting. Use the
shared `BEHAVIOR_CALL_RES` for extraction, incremental splice and repeated deep samples.
The named-dispatch and plugin-reference passes keep their existing meanings. The
new route uses the existing graph fields, with schema 0.13 and answer format 13.

Refuse the special route if source bindings cannot prove the identity of the builtin,
receiver class or target method. The controls include a local or module-level `getattr`
binding, class-name shadowing, an input parameter or ambiguous receiver, a bare
`hasattr` check, a computed name, and a call through a saved attribute. Keep the
same proof on fast and deep. Normal calls and supported third-party routes continue
through the existing resolver. The MVP covers graph-owned ordinary functions and
methods in core source; consumer and nested-function inference can be evaluated separately.

## Preregistered acceptance

| ID | Check |
| --- | --- |
| G1 | Reproduce the gap on published 0.0.53. On fast and deep, the candidate recovers `run → Active._dispatch` through an inline receiver and a once-assigned local receiver. Both shapes execute in the synthetic runtime control. `Active._dispatch` leaves `dead-code high`, `Spare._dispatch` stays in it. |
| G2 | An inferred caller appears in JSON/CLI and actual MCP STDIO `callers` on fresh graphs. An exact-only query excludes the route. Call-site count and argument shape describe the outer call. Ordinary direct calls still resolve. |
| G3 | Run the negative binding and receiver controls on both tiers. Include reachable `hasattr`, a runtime replacement for a shadowed `getattr`, multiple/conditional assignments, nonliteral names, a default operand and a property or customized lookup. An identical method name on another class gains no route. |
| G4 | Full and actual incremental builds retain the edge after an unrelated edit, drop it on removal of the call and update it when its target changes. Exercise fast and deep, plus a repeated deep build with one edge for the call. |
| G5 | On m99 in the slot coordinated with tgsh, run the focused controls, full suite, strict current-graph architecture check and Codemap review on the exact candidate. Compare fast core builds of `Textualize/rich` at `6ac483cbea39cab124dfd3483bba70ffafb71050` from R1-C132. Examine added or removed call pairs and record every new `literal-getattr` pair. This comparison checks the effect on that tree. |

## Candidate preflight

Codex `pde` implemented the candidate on `k99` at base `d24a19a`. The transferred
patch has SHA-256 `a29ba01912f4d6f4a05f83089f7f5af7f3fad195c52ca125abafda29bb3477ea`.
The fast preflight reproduced the gap on the published wheel, verified the inferred
destination and outer argument shape in the candidate, and read the matching callers
through CLI and MCP STDIO. The exact-only MCP query excluded the inferred calls.
The [independent replay](../../research/bench/r1c152/replay.py) and the full suite
are prepared for the coordinated m99 slot.

## Amendment after preflight, before implementation of the guard

An additional runtime control assigned `alias = receiver`, replaced
`alias._dispatch`, then invoked `getattr(receiver, "_dispatch")()`. Python
invoked the replacement and the first candidate pointed to the class method.
Reject the named-receiver proof if the instance has visibly escaped before
the lookup, including assignment to another name, storage in another object,
or passing it as an argument to an arbitrary callable. Keep the unaliased
construction and repeatable direct lookup cases in G1. Add the alias mutation
and a call that receives the object to G3 on both tiers.

The amended patch has SHA-256 `fbe1066738f349922bc4130cba4404499d437b16e7934bc06c97f072acfc5913`.
The `pde` run passed 20 focused tests, including actual incremental and repeated
deep builds. An independent single-core check reproduced the replacement calls at
runtime and verified the expected destinations through fresh fast and deep graphs
and real MCP STDIO. The replacement controls produced no new method edges.

In the k99 Python 3.14 environment, the route-coverage check lacked `accesses:deep`
on both the base and the first candidate. The existing deep-repeat test missed an
ordinary `Engine.run` edge once on the candidate and passed on rerun after the
amendment.

## Acceptance on m99

G1–G4 passed for the final patch, including actual MCP STDIO sessions on both
tiers, retained/retargeted/removed incremental edges, and deep repeat. The `rich`
comparison in G5 kept all 1018 resolved call pairs and added zero new ones. The
targeted suite passed 107 tests, the full suite passed 1592 with 3 optional CLI
skips, and the strict architecture check passed on the current graph. The exact
patch digest, test skips, slot record, and change-set review are in the
[acceptance results](../../research/bench/r1c152/RESULTS.md).
