"""Incremental graph rebuild — recompute only what changed (R1-C9).

A full deep extract of bquant is ~97s, and **~93s of that is the jedi type-inference
tier** (the two passes ``add_behavior(deep=True)`` and ``add_attrflow(deep=True)``);
everything else — griffe load, structural nodes/edges, dispatch, family links,
string-key dataflow — is ~4s together. So the incremental win is entirely in *not
re-running jedi on modules that didn't change*.

The strategy, given that split:

1. Rebuild the **cheap, deterministic** part whole and fresh every time (structural
   base + dispatch + family + dataflow). This is always identical to a full build, so
   there is zero splice risk there.
2. Run the **expensive** jedi passes only on the *affected* modules.
3. **Splice** the two jedi-produced contributions (behavioral ``calls`` edges +
   ``accesses`` edges, and the per-function ``calls``/``control``/``complexity``/
   ``attr_access`` node extras) for the unaffected modules straight from the old graph.

**Affected set** = changed/added/removed modules, plus any module that (a) freshly
imports a changed/added module, or (b) had an old behavioral edge into a changed or
removed module. That covers both fast-tier (import/module resolution to a renamed
symbol) and deep-tier (jedi reaching a changed target) staleness. When the affected
set is large relative to the package, a full rebuild is cheaper and certainly correct,
so we fall back to it.

The acceptance bar (BACKLOG R1-C9) is **byte-identical to a full rebuild**; the test
suite pins exactly that across edit / add / remove scenarios on both tiers.

**That bar is reachable on the fast tier only** — and saying it without a tier was
wrong twice over (R1-C43). Two full *deep* builds of an unchanged tree are not
byte-identical to each other (R1-C42), so there is no fixed artifact to be identical
*to*. Worse, measurement found a divergence this path introduces on its own:

- The splice **freezes a sample.** An edge jedi missed in the old build is copied
  forward verbatim; measured 0 recoveries in 5 incremental builds against 5 in 5 full
  builds of the same tree. "Build it again and see" — the standard answer to tier
  noise — does not work here.
- The splice **blinds the invalidation that would undo it.** ``_affected_modules``
  rule (b) below reads the *old* graph, so a missing edge is a missing reason to
  recompute: editing the module that owns the target left the writer unaffected when
  the edge was absent, and affected when it was present. Same edit, same tree.

The `unresolved` set cannot be indexed by the changed module — not knowing where an
edge went is what `unresolved` *means* — so this is structural for a cache keyed on
its own incomplete answer, not an oversight. What we do about it today is declare it:
``provenance.incremental`` marks such a graph and the diagnostic says what follows.

Measurement: ``gaps/incremental_noise_persistence_2026-09-02.md``.
"""

from __future__ import annotations

import copy
from collections import defaultdict, deque
from pathlib import Path

from codemap.extract.griffe_extractor import (
    add_behavioral_layer, build_structural, collect_samples, extract,
)
from codemap.extract.gsource import has_same_name_package
from codemap.extract.union import BEHAVIOR_CALL_RES, merge_samples
from codemap.model import SPLICED_EDGE_TYPES, Graph
from codemap.provenance import build_provenance, tool_identity
from codemap.scope import diff_scopes

# Behavioral `calls` resolutions produced by add_behavior (vs registry-dispatch,
# which add_dispatch produces whole & fresh — those must NOT be spliced from old).
# R1-C45: the same set is the class `--repeat` merges by quality — what is spliced and
# what is unstable are one list, so it is defined once, beside the merge.
_BEHAVIOR_CALL_RES = BEHAVIOR_CALL_RES
# References from names, type annotations, and bound methods belong to the behavioral
# pass. The consumer/doc references carry other resolutions and belong
# to the repo-scope pass, which the incremental path does not touch.
_BEHAVIOR_REF_RES = frozenset({"name", "annotation", "self"})
# Node-extras keys owned by the two jedi-sensitive passes (spliced for unaffected).
# Shadow metadata (R1-C46/R1-C106) is stamped by the behavioral pass too, so an
# unaffected module keeps it for parity with a full fast build (R1-C9).
# R1-C86: `calls_nested` (calls inside nested defs, counted on the owner) and
# `calls_shadowed` (on the module node) are stamped by the same pass and were missing,
# so every unaffected module with a nested def lost them: on a bquant commit replay, 26
# nodes differed from a full build. A guard now derives the set from the passes.
_BEHAVIORAL_EXTRAS = ("calls", "control", "complexity", "attr_access", "shadows",
                      "decorated_shadows", "calls_nested", "calls_shadowed")
# Old edge types whose target landing in a changed/removed module makes the source
# module stale (it must re-resolve). Only the spliced passes matter here — and the serve
# layer reads the same set to know which ops answer from a spliced class (R1-C44).
_DEP_EDGE_TYPES = SPLICED_EDGE_TYPES

# Above this fraction of modules affected, a full rebuild is cheaper (and trivially
# correct) — no point splicing most of the graph.
_FULL_FALLBACK_FRACTION = 0.5


def _package_prefix(package_path, scope: dict, target_pkg: str) -> str:
    """The package's path relative to the scope root (R1-C86 D0).

    In git mode the scope root is the repository root, so ``research/shared`` or
    ``src/pkg``; in fs mode it is the package's parent, so just ``pkg``. Falls back to
    the package name when the root is unknown or the package is not under it.
    """
    import os
    root = scope.get("root") if scope else None
    if root:
        try:
            rel = os.path.relpath(Path(package_path).resolve(), Path(root).resolve())
        except ValueError:
            rel = ""
        if rel and not rel.startswith(".."):
            return rel.replace("\\", "/")
    return target_pkg


def _path_to_module(rel_path: str, target_pkg: str, prefix: str | None = None) -> str | None:
    """Map a scope file path to a package module id, or None if it's not package code.

    ``bquant/analysis/pipeline.py`` → ``bquant.analysis.pipeline``;
    ``bquant/analysis/__init__.py`` → ``bquant.analysis``; ``bquant/__init__.py`` →
    ``bquant``. Non-``.py`` files and files outside the package return None (they
    don't produce module nodes in a single-package extract).
    """
    p = rel_path.replace("\\", "/")
    if not p.endswith(".py"):
        return None
    prefix = prefix or target_pkg
    # R1-C86 D0: the scope path is relative to the scope root (the git root in git mode),
    # and the package may sit below it — `research/shared/m.py` is `shared.m`.
    if p != prefix + ".py" and not p.startswith(prefix + "/"):
        return None
    parts = [target_pkg] + p[len(prefix) + 1:].split("/") if p.startswith(prefix + "/") else []
    if not parts:
        return None
    if parts[-1] == "__init__.py":
        parts = parts[:-1]
    else:
        parts[-1] = parts[-1][:-3]  # strip .py
    return ".".join(parts)


def _module_indexer(module_ids):
    """Return ``module_of(node_id)`` — the longest module id that owns the node."""
    ordered = sorted(module_ids, key=len, reverse=True)

    def module_of(node_id: str) -> str | None:
        for m in ordered:
            if node_id == m or node_id.startswith(m + "."):
                return m
        return None

    return module_of


def _affected_modules(old_graph, new_graph, base_mods, changed_removed, module_of):
    """Modules whose jedi passes must re-run (see module docstring for the rules)."""
    affected = set(base_mods)
    if any(has_same_name_package(g, g.target) for g in (old_graph, new_graph)):
        affected.update(_changed_import_sources(old_graph, new_graph))
    # rule (a): a module that freshly imports a changed/added module.
    for e in new_graph.edges:
        if e.type == "imports" and e.target in base_mods:
            affected.add(e.source)
    # rule (b): a module whose old behavioral edge targeted a changed/removed module.
    # R1-C43, the limit stated where it lives: this reads the OLD graph, so on the deep
    # tier it is only as complete as that build's jedi sample. An edge the old build
    # missed is a dependency this rule cannot see — measured: with the edge present the
    # writer was invalidated, with the same edge missing it was not, on the same edit.
    for e in old_graph.edges:
        if e.type in _DEP_EDGE_TYPES:
            tgt_mod = module_of(e.target)
            if tgt_mod in changed_removed:
                src_mod = module_of(e.source)
                if src_mod is not None:
                    affected.add(src_mod)
    return affected


def _changed_import_sources(old_graph, new_graph):
    """Revisit unchanged files when their source-layout bindings change."""
    def ambiguities(graph):
        inputs = (graph.provenance or {}).get("inputs") or {}
        return {(item["source"], item["target"], tuple(item["candidates"]))
                for item in inputs.get("ambiguous_imports", ())}

    def bindings(graph):
        return {(e.type, e.source, e.target, e.extras.get("as"),
                 e.extras.get("resolution"), e.extras.get("scope"))
                for e in graph.edges if e.type in {"imports", "export"}}

    changes = bindings(old_graph) ^ bindings(new_graph)
    affected = {src for _, src, *_ in changes}
    affected.update(src for src, *_ in ambiguities(old_graph) ^ ambiguities(new_graph))
    # A caller can resolve through a facade whose own binding changed, even when
    # the old final destination and the caller's import both survive.
    reverse = defaultdict(set)
    for graph in (old_graph, new_graph):
        for edge in graph.edges:
            if edge.type == "imports":
                reverse[edge.target].add(edge.source)
    pending = deque(src for kind, src, *_ in changes if kind == "export")
    visited = set(pending)
    while pending:
        for src in reverse[pending.popleft()] - visited:
            visited.add(src)
            pending.append(src)
    return affected | visited


def _splice_unaffected(new_graph, old_graph, unaffected, module_of) -> None:
    """Copy the two jedi passes' output for unaffected modules from the old graph."""
    for e in old_graph.edges:
        # R1-C86: an edge from a node that no longer exists (a removed module's function)
        # resolves, by longest prefix, to the package's root module — which is unaffected —
        # and was copied forward. A full build has no such edge.
        if e.source not in new_graph.nodes:
            continue
        keep = False
        if e.type == "calls" and e.extras.get("resolution") in _BEHAVIOR_CALL_RES:
            keep = module_of(e.source) in unaffected
        elif e.type == "accesses":
            keep = module_of(e.source) in unaffected
        elif e.type == "references" and e.extras.get("resolution") in _BEHAVIOR_REF_RES:
            keep = module_of(e.source) in unaffected  # R1-C22: name/annotation refs
        if keep:
            new_graph.add_edge(copy.deepcopy(e))
    for nid, node in new_graph.nodes.items():
        if module_of(nid) in unaffected and nid in old_graph.nodes:
            old_extras = old_graph.nodes[nid].extras
            for k in _BEHAVIORAL_EXTRAS:
                if k in old_extras:
                    node.extras[k] = copy.deepcopy(old_extras[k])


def _same_builder(provenance: dict, tier: str, repeat: int = 1) -> str | None:
    """Why the old graph is *not* from this builder — ``None`` when it is (R1-C25).

    A graph with no provenance (pre-0.12) cannot answer, so it is treated as a
    different builder — the conservative direction: a needless full rebuild costs a
    minute, a silently stale graph costs a wrong answer.

    R1-C47: the sample count is part of the builder. ``extras.seen`` on a spliced edge
    means "k of N", and it can only mean that if N is the same N the chain has used all
    along — a request with a different N starts a new chain from a full build.
    """
    if not provenance:
        return "builder-changed"
    if (provenance.get("tool") != tool_identity()
            or provenance.get("tier") != tier):
        return "builder-changed"
    if ((provenance.get("samples") or {}).get("runs", 1)) != repeat:
        return "samples-changed"
    return None


def _full(package_path, *, deep: bool, repeat: int) -> Graph:
    """A full build with the chain's sample count (R1-C47 / D2)."""
    return extract(package_path, deep=deep, repeat=repeat)


def _count_seen(graph: Graph) -> int:
    return sum(1 for e in graph.edges if "seen" in e.extras)


def update_graph(old_graph: Graph, package_path, old_scope: dict, new_scope: dict,
                 *, deep: bool = False, repeat: int = 1) -> tuple[Graph, dict]:
    """Incrementally rebuild ``old_graph`` for the current source tree.

    Returns ``(graph, info)`` where ``info`` records the decision (``mode``:
    ``unchanged`` | ``incremental`` | ``full`` and the affected module list). The cheap
    layers are rebuilt whole; the expensive jedi passes are recomputed for the affected
    modules and spliced from the old graph for the rest.

    On the **fast** tier the result is byte-identical to ``extract(package_path,
    deep=deep)``. On the **deep** tier it is not, and not only because the target moves
    (R1-C42): the spliced regions carry the *previous* build's sample, and the splice
    is self-perpetuating — see the module docstring (R1-C43). Such a graph is stamped
    ``provenance.incremental: true``.

    ``repeat=N`` (R1-C47) makes every place this path samples — the fallback full build
    and the recompute of the affected modules — take N samples in fresh interpreters,
    merged as a full ``--repeat`` build would be. Measured on twenty real commits: the
    chain's misses come from single samples, not from age, so this is the remedy and a
    periodic full rebuild is not. N must equal the old graph's ``samples.runs`` or the
    chain restarts from a full build (``reason: samples-changed``).
    """
    target_pkg = old_graph.target
    tier = "deep" if deep else "fast"
    # R1-C25: the input is not the only thing that can change. `unchanged` below decides
    # from the source tree alone, so an upgraded codemap over an untouched tree used to
    # return yesterday's graph built by yesterday's extractor — the exact confusion the
    # provenance block exists to name. A different tool, tier or sample count is a full
    # rebuild.
    reason = _same_builder(old_graph.provenance, tier, repeat)
    if reason is not None:
        return _full(package_path, deep=deep, repeat=repeat), \
            {"mode": "full", "affected": [], "reason": reason}

    d = diff_scopes(old_scope, new_scope)
    prefix = _package_prefix(package_path, new_scope, target_pkg)
    changed = {m for p in d["changed"] if (m := _path_to_module(p, target_pkg, prefix))}
    added = {m for p in d["added"] if (m := _path_to_module(p, target_pkg, prefix))}
    removed = {m for p in d["removed"] if (m := _path_to_module(p, target_pkg, prefix))}

    # No package .py file changed → a single-package graph is unaffected (doc/consumer
    # edits don't touch it). Return the old graph untouched.
    if not (changed or added or removed):
        return old_graph, {"mode": "unchanged", "affected": []}


    graph, root, module_name, search_path = build_structural(package_path)
    module_ids = {n.id for n in graph.nodes.values() if n.kind == "module"}
    module_of = _module_indexer(module_ids)

    base_mods = (changed | added | removed) & module_ids
    changed_removed = (changed | removed)
    affected = _affected_modules(old_graph, graph, base_mods, changed_removed,
                                 module_of) & module_ids

    if not module_ids or len(affected) >= _FULL_FALLBACK_FRACTION * len(module_ids):
        if repeat > 1:
            # R1-C47: the fallback used to be the chain's weakest point — a 63-module
            # commit reset a --repeat 3 chain to one sample on the replay's third tick.
            return _full(package_path, deep=deep, repeat=repeat), \
                {"mode": "full", "affected": sorted(affected)}
        add_behavioral_layer(graph, root, module_name, search_path, deep=deep)
        graph.provenance = build_provenance(tier=tier, inputs=graph.provenance.get("inputs"))
        return graph, {"mode": "full", "affected": sorted(affected)}

    if repeat > 1:
        # R1-C47 / D2: N fresh interpreters, each restricted to the affected modules;
        # the structural base is rebuilt in each (deterministic, ~4 s) so the merge
        # sees identical nodes. The spliced part keeps its own `seen` — same N (D1).
        graph, stats = merge_samples(collect_samples(package_path, deep=deep,
                                                     runs=repeat, only=affected))
        graph.loaded_schema = None
    else:
        add_behavioral_layer(graph, root, module_name, search_path, deep=deep,
                             behavior_only=affected, attr_only=affected)
        stats = {"runs": 1}
    unaffected = module_ids - affected
    _splice_unaffected(graph, old_graph, unaffected, module_of)
    # R1-C86 D2: the Protocol fan-out (R1-C81 D2) ran inside add_behavioral_layer, before
    # the spliced deep calls existed; run it again so they fan out too (idempotent).
    from codemap.extract.dispatch import add_protocol_dispatch
    add_protocol_dispatch(graph)
    if repeat > 1:
        # `unstable` describes the artifact a reader holds, not the part this tick
        # touched: recount over recomputed and spliced edges alike.
        stats = {"runs": repeat, "unstable": _count_seen(graph)}
    graph.provenance = build_provenance(tier=tier, inputs=graph.provenance.get("inputs"),
                                        incremental=True, samples=stats)
    from codemap.model import check_routes
    check_routes(graph)           # R1-C91 D2: the splice carries old edges forward
    return graph, {"mode": "incremental", "affected": sorted(affected)}
