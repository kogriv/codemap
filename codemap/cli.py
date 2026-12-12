"""codemap CLI (DESIGN §6, §14.1). CLI-AI-first: JSON by default, stable exit codes.

    codemap build  <path> [-o graph.json] [--deep]
                   [--consumer PATH ...] [--docs PATH ...] [--mode thin|full]
    codemap doctor [--json]
        probe griffe and jedi with a question whose answer is known (R1-C64)
    codemap scope  <path> [--consumer PATH ...] [--docs PATH ...] [--no-git] [--json]
                   | --diff A.meta.json B.meta.json   → input scope manifest (M19.A)
    codemap query  <name> (--graph g.json | --build <path>) [--format json|text]
    codemap report <kind> (--graph g.json | --build <path>) [--format markdown|json]
        kinds: api-surface | dependencies | dead-code | behavior | impact --symbol X
    codemap export <kind> (--graph g.json | --build <path>) [-o out]
        rag                          → JSONL chunks (consumer A)
        vault -o <dir>               → Obsidian vault tree (consumer B)
        mermaid --mkind class|deps|calls [--scope X] [--root Y] [--depth N]
        scip -o <file>               → SCIP index (defs + symbol info; interop, R1-C1)
        ctags [-o tags]              → universal-ctags tags file (defs; editor interop, R1-C2)
        docs                         → living documentation (subsystem-organized, R1-C15)
    codemap review [diff|-] (--graph g.json | --build <path>) [--format markdown|json]
        unified diff (or stdin) → risk-sorted change-set review (M15/F17)
    codemap serve  (--graph g.json | --build <path>) [--source-root DIR] [--mcp]
                   [--watch [--interval S] [--debounce S]]
        warm resident process: line-delimited JSON stdio, or MCP with --mcp (M17);
        --watch follows the graph file and reloads itself when it is rebuilt (M3.2)
    codemap watch  <path> -o graph.json [--interval S] [--debounce S] [--deep] …
        source tree → incremental rebuild loop, so the artifact stays current (M3.2);
        the debounce is adaptive — one save settles fast, a burst still coalesces
    codemap refresh <graph.json>
        rebuild a graph from the recipe recorded beside it at build time (M18)
    codemap route  <capability> <question> [--root DIR]
        forward a capability to an opt-in external tool (DESIGN §13.1; needs
        codemap.toml [integrations].enabled + the tool installed)
    codemap semantic <query> (--graph g.json | --build <path>) [--root DIR] [--limit N]
        semantic search via an opt-in adapter, enriched to codemap symbols (R1-C16)
    codemap pack (--graph g.json | --build <path>) [--budget N] [--seed X …] [--direction both|uses]
        token-budgeted context pack: most relevant graph slice under N tokens (R1-C6)
"""

from __future__ import annotations

import argparse
import contextlib
import math
import os
import json
import sys
import time
from pathlib import Path

from codemap import store
from codemap.diagnostics import diagnostics
from codemap.extract import extract, extract_repo
from codemap.extract.roots import root_problems, roots_base
from codemap.provenance import build_provenance
from codemap.query import Query
from codemap.serve import (
    build_query_result,
    build_vault,
    render_api_surface,
    render_architecture,
    render_behavior,
    render_dead_code,
    render_dependencies,
    render_impact,
    render_mermaid,
    render_rag,
)

_REPORTS = {
    "api-surface": render_api_surface,       # takes Graph
    "dependencies": render_dependencies,     # takes Query
    "dead-code": render_dead_code,           # takes Query
    "behavior": render_behavior,             # takes Query
    "architecture": render_architecture,     # takes Query (M16/A9)
}
_REPORT_KINDS = sorted(_REPORTS) + ["impact", "communities", "flows"]  # extra args


def _emit_answer(text: str) -> None:
    """Print a markdown answer with the answer-format trailer (R1-C63).

    One seam rather than a line in every renderer: the renderers stay pure functions of the
    graph, and there is one place to forget rather than nine. The trailer is what a consumer
    diffing our output sees when the *shape* of an answer changes deliberately — 0.0.20
    changed the gate's lines while the graph stayed byte-identical, and on a text diff that
    looked exactly like the #20 defect, where the text moved between runs of one version. The
    only thing that told them apart was a message written by hand.
    """
    from codemap.model import ANSWER_FORMAT, SCHEMA_VERSION
    print(text, end="")
    if not text.endswith("\n"):
        print()
    print(f"_answer format {ANSWER_FORMAT} · schema {SCHEMA_VERSION}_")


def _graph_from(args, *, snapshot: bool = False):
    if getattr(args, "build", None):
        graph = extract(args.build, deep=getattr(args, "deep", False))
        return (graph, None) if snapshot else graph
    if getattr(args, "graph", None):
        if not os.path.exists(args.graph):
            # R1-C119: said before any work, with the command that makes one.
            raise SystemExit(f"error: no graph at {args.graph} — build it first: "
                             f"`codemap build <package> -o {args.graph}`")
        graph, mtime = store.load_snapshot(args.graph)
        if getattr(args, "func", None) not in (_cmd_check, _cmd_serve):
            _warn_if_behind(args.graph, graph, args)
        _warn_if_newer_tool(args.graph, graph)
        return (graph, mtime) if snapshot else graph
    raise SystemExit("error: need --graph <file> or --build <path>")


def _warn_if_newer_tool(path: str, graph) -> None:
    """R1-C91 D4: a cold read of a graph from a newer codemap says so, once, on stderr."""
    from codemap.diagnostics import newer_tool_diagnostic
    d = newer_tool_diagnostic(graph)
    if d:
        print(f"[warning] {path}: {d['message']} {d['consequence']}", file=sys.stderr)


def _warn_if_behind(path: str, graph, args_for_currency=None) -> None:
    """R1-C85 D4: a cold read of a graph behind its tree says so, once, on stderr.

    `check` prints its own currency line and `serve` puts it in every envelope; every
    other reader of `--graph` answered about an older tree without a word. Silent when
    current or unknown, so stdout and exit codes never change.
    """
    from codemap.serve.currency import graph_currency
    prov = graph.provenance or {}
    c = graph_currency(path, prov.get("scope_id"), roots=prov.get("roots"),
                       target=graph.target, base=getattr(args_for_currency, "source_root", None))
    if c.get("status") == "behind":
        counts = (f" ({c.get('added', 0)} added, {c.get('changed', 0)} changed, "
                  f"{c.get('removed', 0)} removed since it was built)" if "changed" in c else "")
        print(f"[warning] {path} is behind its source tree{counts} — answers describe the "
              "older tree; rebuild", file=sys.stderr)
    elif c.get("status") == "unknown":
        # R1-C90 D2: "could not check" is said, once — silence read as "current".
        print(f"[note] could not check {path} against the source tree: {c.get('reason')}",
              file=sys.stderr)


def _refuse_bad_roots(args) -> bool:
    """R1-C84: print every unreadable ``--consumer``/``--docs`` root; True means refuse (exit 2).

    Checked before anything is built — a `--deep` core pass must not spend minutes on a
    graph that will lack a root — and before ``-o`` is touched.
    """
    problems = root_problems(tuple(getattr(args, "consumer", None) or ()),
                             tuple(getattr(args, "docs", None) or ()))
    for p in problems:
        print(f"error: {p}", file=sys.stderr)
    return bool(problems)


def _cmd_build(args) -> int:
    incr_info = None
    repeat = getattr(args, "repeat", None)
    repeat = 1 if repeat is None else repeat
    # R1-C45 / D7: refused out loud, never swallowed. The fast tier is byte-stable and CI
    # pins it, so N runs there buy nothing and cost N minutes. With --incremental the flag
    # is allowed since R1-C47: N is a property of the chain, and a different N restarts it.
    if repeat < 1:
        print("error: --repeat must be >= 1", file=sys.stderr)
        return 2
    if repeat > 1 and not args.deep:
        print(f"error: --repeat {repeat} needs --deep — the fast tier is byte-stable, so "
              "repeating it unions identical samples", file=sys.stderr)
        return 2
    if _refuse_bad_roots(args):
        return 2
    if args.out:
        # R1-C119: the parent directory exists before the parse, not after it — a fresh clone has no
        # `.codemap/`, and the whole extraction used to run and then fail on writing.
        try:
            Path(args.out).resolve().parent.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            print(f"error: cannot create the directory for {args.out}: {exc.strerror}", file=sys.stderr)
            return 2
    input_scope = _resolve_scope_quietly(args) if args.out else None
    if args.consumer or args.docs:
        core_graph = None
        if getattr(args, "incremental", False) and args.out:
            # R1-C86 D1: the core is updated incrementally; the consumer and doc scans
            # (deterministic `ast`, ~6 s on bquant) rerun in full on top of it.
            core_graph, incr_info = _incremental_core(args, repeat)
        graph = extract_repo(
            args.path,
            consumers=tuple(args.consumer or ()),
            docs=tuple(args.docs or ()),
            mode=args.mode,
            deep=args.deep,
            repeat=repeat,
            core_graph=core_graph,
        )
    elif getattr(args, "incremental", False) and args.out:
        graph, incr_info = _incremental_build(args)
    else:
        graph = extract(args.path, deep=args.deep, repeat=repeat)
    # R1-C25: stamp the input's identity into the graph itself. The scope manifest is
    # resolved here once and reused for the sidecar below — the graph gets the part that
    # must travel with it (scope_id, source commit), the sidecar keeps the rebuild recipe.
    scope = _resolve_scope_quietly(args)
    graph.provenance = build_provenance(
        tier="deep" if args.deep else "fast", scope=scope,
        # roots come from extract_repo in this same call; never inherited from a graph
        # loaded off disk, which is how a stale scope would sneak into a fresh build.
        roots=graph.provenance.get("roots") if (args.consumer or args.docs) else None,
        inputs=_inputs_with_membership(graph, scope, args),
        # R1-C43: this call *overwrites* whatever update_graph stamped, so the flag has
        # to be re-derived here or it is lost. `unchanged` counts as carried over too —
        # nothing in that graph was recomputed by this build at all.
        incremental=(incr_info or {}).get("mode") in ("incremental", "unchanged"),
        # R1-C45: same trap — the extractor stamped the sample count; carry it, or a
        # `--repeat 3` graph leaves here saying `runs: 1`.
        samples=graph.provenance.get("samples"))
    # R1-C21: a well-formed but vacuous graph must announce itself — silence is what
    # lets an unparsed layout read as a clean bill of health downstream.
    for d in diagnostics(graph):
        # each check owns its severity and its consequence — a note is not a warning (#8)
        text = " ".join(p for p in (d["message"], d.get("consequence")) if p)
        print(f"[{d.get('severity', 'warning')}] {text}", file=sys.stderr)
    if args.out:
        _report_completeness_drop(args.out, graph)
        store.save(graph, args.out)
        # M18: record the build recipe beside the graph so `codemap refresh` can
        # rebuild it, and so the graph's age is meaningful to `serve`/stats.
        # M19.A: also record the input scope manifest (scope_id + profile + git).
        from codemap.freshness import write_meta
        base = str(roots_base(args.path, tuple(args.consumer or ()), tuple(args.docs or ())))
        recipe_out = getattr(args, "recipe_output", None)
        recipe = (_build_recipe(args, out=recipe_out, incremental=args.incremental)
                  if recipe_out else getattr(args, "_argv", []))
        try:
            write_meta(args.out, argv=recipe, cwd=os.getcwd(), target=graph.target, scope=scope,
                       roots_base=base, strict=bool(recipe_out), source_verified=bool(
                           input_scope and scope and input_scope["scope_id"] == scope["scope_id"]))
        except OSError as exc:
            print(f"error: could not write staged build recipe: {exc}", file=sys.stderr)
            return 2
        if incr_info is not None:
            # R1-C92: a full build that had a reason says it — computed, never shown, before.
            why = f" ({incr_info['reason']})" if incr_info.get("reason") else ""
            print(f"[incremental] {incr_info['mode']}: "
                  f"{len(incr_info['affected'])} module(s) recomputed{why}", file=sys.stderr)
        print(args.out)
    else:
        print(store.dumps(graph))
    return 0


def _report_completeness_drop(out: str, graph) -> None:
    """Compare a fresh build with the graph it is about to overwrite (R1-C59).

    The one moment both builds of an input are in hand without anyone asking: the previous
    graph is still on disk at ``-o``. Read it before the write and say when an edge class
    shrank on the **same** input — on one input that is the builder (tool, dependency,
    sampling), never the code. A warning, not a refusal: rebuilding with a new tool is
    legitimate, and the build still succeeds.

    A file that exists and cannot be read is not a file that is absent (R1-C27), so it is
    named; a missing file is the first build, and there is nothing to say.
    """
    from codemap.provenance import completeness_drops, describe_drops
    if not Path(out).exists():
        return
    try:
        previous = store.load(out)
    except Exception as exc:  # any unreadable previous graph — never fatal to a build
        print(f"[note] the graph already at {out} could not be read "
              f"({type(exc).__name__}); completeness against it not compared",
              file=sys.stderr)
        return
    drops = completeness_drops(previous, graph)
    if drops:
        print(f"[warning] {describe_drops(drops)} — against the graph this build replaces. "
              "Same input, fewer edges: the difference is the builder (the tool, a "
              "dependency, or the deep tier's sampling), not the code; whatever reads "
              "those edges now answers from less than before.", file=sys.stderr)


def _inputs_with_membership(graph, scope, args):
    """The extractor's ``inputs`` block plus the manifest membership result (R1-C41).

    Computed here because it is the one place that holds both sides: the graph and the
    scope manifest that claims to describe its input. The *result* travels in the graph
    (beside ``skipped``, which carries the same kind of fact) because build-time stderr
    never reaches whoever reads the artifact an hour later, possibly without the sidecar.

    Omitted entirely when no manifest resolved — that is "could not compare", and writing
    a zero there would turn an unknown into a clean bill of health.
    """
    inputs = dict(graph.provenance.get("inputs") or {})
    if not scope:
        return inputs or None
    from codemap.scope import unlisted_files
    base = roots_base(args.path, tuple(args.consumer or ()), tuple(args.docs or ()))
    inputs["unlisted"] = unlisted_files(
        (n.file for n in graph.nodes.values() if n.file), scope, base=base)
    return inputs


def _resolve_scope_quietly(args):
    """The input scope manifest, or None. Never fatal — a build must not fail on it."""
    from codemap.scope import resolve_scope
    try:
        return resolve_scope(args.path, consumers=tuple(args.consumer or ()),
                             docs=tuple(args.docs or ()))
    except Exception:
        return None


def _incremental_build(args):
    """Incremental rebuild (R1-C9): reuse the old --out graph + its scope sidecar.

    Falls back to a full extract when there's no prior graph/scope to build on (first
    build, missing sidecar, or a different target).
    """
    from codemap.freshness import read_meta
    from codemap.incremental import update_graph
    from codemap.scope import resolve_scope
    old_meta = read_meta(args.out)
    old_scope = (old_meta or {}).get("scope")
    if not (Path(args.out).exists() and old_scope):
        return extract(args.path, deep=args.deep, repeat=getattr(args, "repeat", None) or 1), \
            {"mode": "full", "affected": []}
    old_graph = store.load(args.out)
    repeat = getattr(args, "repeat", None) or 1
    why = _sidecar_mismatch(old_meta, old_graph)
    if why:
        return extract(args.path, deep=args.deep, repeat=repeat), \
            {"mode": "full", "affected": [], "reason": why}
    new_scope = resolve_scope(args.path)
    if old_graph.target != Path(args.path).resolve().name:
        return extract(args.path, deep=args.deep, repeat=repeat), {"mode": "full", "affected": []}
    return update_graph(old_graph, args.path, old_scope, new_scope, deep=args.deep,
                        repeat=repeat)


def _core_subgraph(graph, offset: str = ""):
    """The core part of a repo-scoped graph: core nodes, and edges whose source is one (R1-C86).

    ``offset`` is the core's parent relative to the graph's path base (R1-C31). A repo
    build re-roots core files by it, and `extract_repo` will do so again, so it is
    stripped here or an unchanged core would come back with the prefix twice.
    """
    import copy
    from codemap.model import Graph
    core = Graph(target=graph.target)
    core.provenance = dict(graph.provenance or {})
    core.provenance.pop("roots", None)
    pre = f"{offset}/" if offset not in ("", ".") else ""
    for nid, n in graph.nodes.items():
        if (n.extras or {}).get("root", "core") == "core":
            n = copy.copy(n)
            if pre and n.file and n.file.startswith(pre):
                n.file = n.file[len(pre):]
            core.nodes[nid] = n
    core.edges = [e for e in graph.edges if e.source in core.nodes]
    return core


def _sidecar_mismatch(old_meta, old_graph) -> str | None:
    """R1-C92 D1: the sidecar is the incremental baseline only if it describes this graph.

    `meta.scope` and the graph's `provenance.scope_id` are written by one build and are
    equal for a pair that belongs together. A graph replaced from outside (an atomic `mv`
    of a fresh build) with the old sidecar left beside it made the next incremental build
    diff against another tree: a graph 0 next to meta 1 missed every edit between 0 and 1
    and still said `incremental`.
    """
    meta_id = ((old_meta or {}).get("scope") or {}).get("scope_id")
    graph_id = (old_graph.provenance or {}).get("scope_id")
    if meta_id and graph_id and meta_id != graph_id:
        return "the sidecar describes another build than the graph"
    return None


def _incremental_core(args, repeat):
    """Update the core of an existing repo-scoped graph at ``args.out`` (R1-C86 D1).

    Returns ``(core_graph or None, info)``; None means "build the core in full" (first
    build, no sidecar scope, a different target, or a graph that was not repo-scoped).
    """
    from codemap.freshness import read_meta
    from codemap.incremental import update_graph
    from codemap.scope import resolve_scope
    old_meta = read_meta(args.out)
    old_scope = (old_meta or {}).get("scope")
    if not (Path(args.out).exists() and old_scope):
        return None, {"mode": "full", "affected": []}
    old_graph = store.load(args.out)
    if old_graph.target != Path(args.path).resolve().name or \
            not (old_graph.provenance or {}).get("roots"):
        return None, {"mode": "full", "affected": []}
    why = _sidecar_mismatch(old_meta, old_graph)
    if why:
        return None, {"mode": "full", "affected": [], "reason": why}
    from codemap.extract.roots import _rel_to
    consumers, docs = tuple(args.consumer or ()), tuple(args.docs or ())
    new_scope = resolve_scope(args.path, consumers=consumers, docs=docs)
    offset = _rel_to(Path(args.path).resolve().parent, roots_base(args.path, consumers, docs))
    return update_graph(_core_subgraph(old_graph, offset), args.path, old_scope, new_scope,
                        deep=args.deep, repeat=repeat)


def _build_recipe(args, *, out, incremental: bool) -> list[str]:
    """Single build replay for a watcher or a graph published from a staging file."""
    argv = ["build", args.path, "-o", out]
    if incremental:
        argv.append("--incremental")
    if args.deep:
        argv.append("--deep")
    if (getattr(args, "repeat", None) or 1) > 1:
        argv += ["--repeat", str(args.repeat)]  # R1-C47: N is a property of the chain
    for c in args.consumer or ():
        argv += ["--consumer", c]
    for d in args.docs or ():
        argv += ["--docs", d]
    if args.mode != "thin":
        argv += ["--mode", args.mode]
    return argv


def _watch_build_argv(args) -> list[str]:
    return _build_recipe(args, out=args.out, incremental=True)


def _watch_start_is_stale(out: str, scope_id: str) -> bool:
    """Does the graph at ``out`` predate the tree we are about to watch? (M3.2)

    Missing graph, missing/unreadable sidecar, or a different recorded ``scope_id`` all
    mean *rebuild now*. An unreadable sidecar is treated as stale on purpose: "I cannot
    tell" must not resolve to "it is fine".
    """
    from codemap.freshness import read_meta
    if not Path(out).exists():
        return True
    meta = read_meta(out) or {}
    return (meta.get("scope") or {}).get("scope_id") != scope_id


def _cmd_watch(args) -> int:
    """Watch the source tree and keep ``-o`` current by incremental rebuild (M3.2).

    The three bricks were already in place — `build --incremental` (R1-C9), honest
    freshness + `reload` (issue #3), the scope manifest as the definition of "changed"
    (M19.A). This is the loop that joins them, and it decides nothing itself: the rebuild
    fires when `scope_id` moves and the tree has been quiet for `--debounce`.

    Pair it with `codemap serve --watch` for the full source→answer loop; run it alone to
    keep a graph current for CI or for cold `codemap query` calls.
    """
    from codemap.watch_lifetime import OwnerGone, WatchLockError, writer_lock

    if _invalid_watch_interval(args):
        return 2
    owner = _watch_owner(args)
    if _refuse_bad_roots(args):
        return 2
    if os.path.basename(args.out) in ("", ".", ".."):
        print(f"[watch] {args.out}: specify a graph file with -o", file=sys.stderr)
        return 2
    try:
        with writer_lock(Path(args.out)):
            return _watch_loop(args, owner)
    except WatchLockError as exc:
        print(f"[watch] {args.out}: {exc}", file=sys.stderr)
        return 2
    except OwnerGone:
        return 0


def _invalid_watch_interval(args) -> bool:
    if not math.isfinite(args.interval) or args.interval < 0:
        print("[watch] --interval must be finite and non-negative", file=sys.stderr)
        return True
    return False


def _watch_owner(args):
    if os.name == "posix" and not getattr(args, "keep_alive", False):
        from codemap.watch_lifetime import WatchOwner
        return WatchOwner()
    return None


def _watch_loop(args, owner) -> int:
    from codemap.watch import DebouncedPoller, scope_probe

    if owner:
        owner.check()
    consumers = tuple(args.consumer or ())
    docs = tuple(args.docs or ())
    build_args = argparse.Namespace(
        path=args.path, out=args.out, deep=args.deep, consumer=args.consumer,
        docs=args.docs, mode=args.mode, incremental=True,
        repeat=getattr(args, "repeat", None) or 1,
        _argv=_watch_build_argv(args))

    reported: set[str] = set()

    def rebuild(scope_id: str) -> bool:
        if owner:
            owner.check()
        started = time.monotonic()
        try:
            # `build` prints the output path on stdout; in a loop that is repeated noise,
            # and it would pollute a pipeline this watcher is composed into. Everything
            # this command says goes to stderr — stdout stays empty on purpose.
            with contextlib.redirect_stdout(sys.stderr):
                rc = _cmd_build(build_args)
            if rc != 0:
                # R1-C84: a refusal returns 2 rather than raising (a root deleted while
                # watching); it is a failed rebuild, never "rebuilt".
                raise RuntimeError(f"build exited {rc}")
        except Exception as exc:
            # A failed rebuild leaves the previous graph in place, and says so. Silence
            # here would be the same defect this project keeps fixing: a stale answer
            # that looks current. Returning False keeps this tree version pending, so a
            # transient failure is retried instead of being mistaken for success — but
            # the message is printed once per version, or a broken tree would spam.
            if scope_id not in reported:
                reported.add(scope_id)
                print(f"[watch] rebuild FAILED ({type(exc).__name__}: {exc}) — "
                      f"{args.out} still holds the previous graph; retrying while the "
                      f"tree stays like this", file=sys.stderr)
            return False
        print(f"[watch] {args.out} rebuilt in {time.monotonic() - started:.1f}s "
              f"({scope_id[:14]}…)", file=sys.stderr)
        return True

    probe = scope_probe(args.path, consumers=consumers, docs=docs)
    current = probe()
    if _watch_start_is_stale(args.out, current):
        # Starting a watcher over an artifact that is already behind the tree, and then
        # waiting for the *next* edit, is silent staleness with a progress message. The
        # sidecar records the scope_id the graph was built from (M19.A), so "already
        # behind" is a comparison, not a guess.
        rebuild(current)
    if owner:
        owner.check()
    poller = DebouncedPoller(probe, rebuild, interval=args.interval,
                             debounce=args.debounce,
                             quick_debounce=args.quick_debounce, size=probe.size,
                             sleep=owner.sleep if owner else time.sleep)
    print(f"[watch] {args.path} → {args.out} (poll {args.interval}s, debounce "
          f"{args.quick_debounce}s for ≤{DebouncedPoller.QUICK_MAX} file(s), "
          f"{args.debounce}s for a burst; Ctrl-C to stop)", file=sys.stderr)
    try:
        poller.run(cycles=args.cycles)
    except KeyboardInterrupt:
        print("\n[watch] stopped", file=sys.stderr)
    return 0


def _cmd_doctor(args) -> int:
    """Probe each dependency with a question whose answer is known (R1-C64).

    Exit 0 when every probe answers as expected, 1 otherwise. A dependency that imports
    and answers wrongly is the case this exists for: it never breaks a build, it makes the
    graph poorer while the graph still declares its tier.
    """
    from codemap.extract.probe import render, run_probes
    report = run_probes()
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True, ensure_ascii=False))
    else:
        print(render(report), end="")
    return 0 if report["ok"] else 1


def _cmd_scope(args) -> int:
    """Resolve/print the input scope manifest, or diff two (M19.A)."""
    from codemap.scope import resolve_scope, diff_scopes
    if args.diff:
        from codemap.freshness import read_meta
        metas = []
        for p in args.diff:
            m = read_meta(p) if p.endswith(".meta.json") else None
            if m is None:  # allow passing the graph path or the sidecar path
                import json as _json
                try:
                    m = _json.loads(Path(p).read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    raise SystemExit(f"error: cannot read scope/meta from {p!r}")
            metas.append(m.get("scope", m))  # sidecar has {scope:{…}}; or a raw manifest
        d = diff_scopes(metas[0], metas[1])
        print(json.dumps(d, indent=2))
        return 0 if not (d["added"] or d["removed"] or d["changed"]) else 1
    if not args.path:
        raise SystemExit("error: scope needs <path> (or --diff A B)")
    if _refuse_bad_roots(args):
        return 2
    scope = resolve_scope(args.path, consumers=tuple(args.consumer or ()),
                          docs=tuple(args.docs or ()), use_git=not args.no_git)
    if args.json:
        print(json.dumps(scope, indent=2, sort_keys=True))
    else:
        p = scope["profile"]
        g = scope["git"]
        print(f"scope_id: {scope['scope_id']}")
        print(f"root:     {scope['root']}")
        print(f"files:    {p['file_count']}  ({p['total_bytes']} bytes, {p['loc_total']} loc)")
        if g.get("mode") == "git":
            print(f"git:      {g['ref']} @ {g['commit'][:10]}  dirty={g['dirty']}"
                  + (f" ({len(g['dirty_files'])} files)" if g["dirty"] else ""))
        else:
            print("git:      (fs mode — not a git repo / --no-git)")
        print("by_role:  " + ", ".join(f"{r}={v['files']}" for r, v in p["by_role"].items()))
        print("by_ext:   " + ", ".join(f"{e}={v['files']}" for e, v in p["by_ext"].items()))
    return 0


def _cmd_query(args) -> int:
    q = Query(_graph_from(args))
    result = build_query_result(q, args.name)
    if args.format == "text":
        _print_query_text(result)
    else:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if (result["matches"] or result["defined_at"] or result.get("column")) else 1


def _print_query_text(r) -> None:
    print(f"# {r['name']}")
    print("defined at:", ", ".join(r["defined_at"]) or "—")
    for m in r["matches"]:
        loc = f" — {m['file']}:{m['lines'][0]}" if m.get("file") and m["lines"][0] else ""
        dep = " [deprecated]" if m.get("deprecated") else ""
        print(f"  - {m['id']} ({m['kind']}){loc}{dep}")
        # R1-C33: the declared shape, on the line below the location. A class shows its
        # own constructor under that name — not as if the class had a signature.
        if m.get("signature"):
            print(f"      {m['signature']}")
        elif m.get("constructor"):
            print(f"      constructor: {m['constructor']}")
    for mid, dep in r.get("modules", {}).items():
        print(f"\n[{mid}]")
        print("  imports:", ", ".join(dep["dependencies"]) or "—")
        print("  imported by:", ", ".join(dep["dependents"]) or "—")
    for cid, h in r.get("classes", {}).items():
        print(f"\n[{cid}]")
        print("  bases:", ", ".join(h["bases"]) or "—")
        print("  subclasses:", ", ".join(h["subclasses"]) or "—")
        if h.get("implements"):
            print("  implements:", ", ".join(h["implements"]))
        if h.get("implementers"):
            print("  implementers (registry family):", ", ".join(h["implementers"]))
        if h.get("family"):
            print("  family siblings:", ", ".join(h["family"]))
        if h.get("registered_as"):
            reg = h["registered_as"]
            print(f"  register with: @{reg.get('decorator','?').rsplit('.',1)[-1]}('{reg.get('key')}')")
    for fid, h in r.get("functions", {}).items():
        print(f"\n[{fid}]")
        print("  calls:", ", ".join(h["callees"]) or "—")
        print("  called by:", ", ".join(h["callers"]) or "—")
        if h.get("columns"):
            c = h["columns"]
            if c.get("reads"):
                print("  reads columns:", ", ".join(c["reads"]))
            if c.get("writes"):
                print("  writes columns:", ", ".join(c["writes"]))
    for aid, acc in r.get("attributes", {}).items():
        print(f"\n[{aid}] attribute")
        if acc.get("reads"):
            print("  read by:", ", ".join(acc["reads"]))
        if acc.get("writes"):
            print("  written by:", ", ".join(acc["writes"]))
    for sid, by_root in r.get("used_by", {}).items():
        if by_root:
            summary = ", ".join(f"{root}: {n}" for root, n in sorted(by_root.items()))
            print(f"\n[{sid}] used by → {summary}")
    col = r.get("column")
    if col:
        print(f"\n[column '{r['name']}'] string-key dataflow")
        print("  written by:", ", ".join(col["writes"]) or "—")
        print("  read by:", ", ".join(col["reads"]) or "—")


def _cmd_tests(args) -> int:
    """Which tests exercise a symbol — ending in a line you can paste (R1-C24)."""
    from codemap.serve.session import Session
    session = Session(_graph_from(args))
    op = "covers" if args.covers else "tests"
    key = "test" if args.covers else "symbol"
    payload = {key: args.name, "depth": args.depth, "cap": args.cap}
    if not args.covers:
        payload["all_bands"] = args.all_bands
    env = session.handle({"op": op, "args": payload})
    if not env.get("ok"):
        print(env.get("error", "not found"), file=sys.stderr)
        return 1
    r = env["result"]
    if args.format == "json":
        print(json.dumps(r, ensure_ascii=False, indent=2))
        return 0 if (r.get("tests") or r.get("symbols")) else 1
    if args.covers:
        print(f"# {r['node_id'] or r['test']} covers {r['total']} symbol(s)")
        for row in r["symbols"]:
            print(f"  {row['distance']}  {row['id']}")
    else:
        print(f"# tests for {r['symbol']} — confidence: {r['confidence']}"
              + (f", {r['distance']} hop(s) away" if r["distance"] else ""))
        for row in r["tests"]:
            far = f"   (distance {row['distance']})" if args.all_bands else ""
            print(f"  {row['node_id']}{far}")
        nb = r.get("next_band")
        if nb and not args.all_bands:   # R1-C80 D2
            print(f"  … {nb['count']} more test(s) at distance {nb['distance']} — "
                  "`--all-bands` lists them")
    for c in r["caveats"]:
        print(f"  · {c}", file=sys.stderr)
    ids = [row["node_id"] for row in r.get("tests", []) if row.get("node_id")]
    if ids:
        local, note = _local_nodeids(ids, args)
        print("\npytest " + " ".join(local))
        if note:
            print(f"  · {note}", file=sys.stderr)
    return 0 if (r.get("tests") or r.get("symbols")) else 1


def _local_nodeids(ids: list[str], args) -> tuple[list[str], str | None]:
    """Graph-relative pytest ids → ids that run from the current directory (R1-C31, #12).

    A graph's paths are relative to the roots' common origin, which is a *location* and so
    is deliberately absent from the artifact (design D5) — it lives in the build sidecar,
    which never travels. That split is right, and it left this line wrong in the one place
    it is meant to be pasted: build with roots one level down (`research/core`,
    `research/tests`) and the printed `pytest tests/test_mod.py::test_f` names a path that
    does not exist from where the user stands, while looking exactly like one that does.

    Resolved here, in the local command, and only against a file that **is actually
    there**: a rewrite that cannot be verified is not printed, and the caveat says which
    directory the untouched path belongs to instead of leaving the reader to find out from
    pytest. The op's own payload keeps the graph-relative id, which is the portable one.

    R1-C83: a graph built on another machine (or another checkout) records a directory
    that is not here. One base was tried, so a line that ran fine from the repo root still
    drew "could not be located", and from anywhere else there was no way to name the root.
    Now ``--source-root`` is the only base when given; otherwise the sidecar's directory if
    it exists here, then the current one — each path against the first base where that
    file is, so nothing unverified is printed.
    """
    from codemap.freshness import read_meta
    meta = read_meta(getattr(args, "graph", None) or "") or {}
    recorded = meta.get("roots_base")
    explicit = getattr(args, "source_root", None)
    if explicit:
        bases = [explicit]
    else:
        bases = [b for b in (recorded,) if b and os.path.isdir(b)] + [os.getcwd()]
    out, missing = [], 0
    for nid in ids:
        path, sep, tail = nid.partition("::")
        for b in bases:
            full = os.path.join(b, path)
            if os.path.exists(full):
                out.append(os.path.relpath(full, os.getcwd()) + sep + tail)
                break
        else:
            out.append(nid)
            missing += 1
    if missing:
        if explicit:
            return out, (f"{missing} of {len(ids)} path(s) not found under `--source-root "
                         f"{explicit}` and are printed as the graph stores them")
        if not recorded:
            return out, ("paths are relative to the build roots' common directory — run from "
                         "there, pass `--source-root`, or rebuild with this codemap so the "
                         "sidecar records it")
        tried = " and ".join(f"`{b}`" for b in bases)
        away = ("" if os.path.isdir(recorded) else
                f" (the graph was built in `{recorded}`, which is not on this machine)")
        return out, (f"{missing} of {len(ids)} path(s) could not be located under {tried}{away} "
                     f"and are printed as the graph stores them — pass `--source-root` with "
                     f"the directory the graph's paths are relative to")
    if recorded and not explicit and not os.path.isdir(recorded):
        return out, (f"the graph was built in `{recorded}`, which is not on this machine; "
                     f"paths located from the current directory")
    return out, None


def _cmd_report(args) -> int:
    graph = _graph_from(args)
    if args.format == "json":
        # R1-C32 (#14): this branch used to print the whole graph — for every kind, so
        # three different reports produced byte-identical output and `args.kind` was never
        # read. A consumer that asked for json got a valid document that was not the one it
        # asked for: no refusal, a substitution, which passes "did I get an answer?".
        print(json.dumps(_report_json(graph, args), ensure_ascii=False, indent=2))
        return 0
    if args.kind == "impact":
        if not args.symbol:
            raise SystemExit("error: report impact needs --symbol <name>")
        _emit_answer(render_impact(Query(graph), args.symbol, depth=args.depth,
                        flow_depth=args.flow_depth))
        return 0
    if args.kind in ("communities", "flows"):
        from codemap.serve.subsystems import render_communities, render_flows
        q = Query(graph)
        out = (render_communities(q) if args.kind == "communities"
               else render_flows(q, args.symbol, depth=args.depth))
        _emit_answer(out)
        return 0
    if args.kind == "dead-code":
        from codemap.serve.audit import load_dead_code_whitelist
        root = getattr(args, "source_root", None) or os.getcwd()
        whitelist, wl_error = load_dead_code_whitelist(root)
        _emit_answer(render_dead_code(Query(graph),
                               whitelist=whitelist,
                               min_confidence=args.min_confidence,
                               whitelist_error=wl_error, public=args.public))
        return 0
    renderer = _REPORTS[args.kind]
    payload = renderer(graph) if args.kind == "api-surface" else renderer(Query(graph))
    _emit_answer(payload)
    return 0


def _report_json(graph, args) -> dict:
    """The requested report, structured. Every kind the CLI accepts has one."""
    if args.kind == "impact":
        if not args.symbol:
            raise SystemExit("error: report impact needs --symbol <name>")
        q = Query(graph)
        # same resolution the markdown form uses (F23: short name / full id / re-export),
        # and the same shape: a name can legitimately name more than one definition.
        ids = q.impact_targets(args.symbol)
        return {"kind": "impact", "target": graph.target, "symbol": args.symbol,
                "matched": ids,
                # R1-C40: the flows the change lands on ride next to the blast radius,
                # not inside it — two answers with two different partialities.
                "reports": [{"id": sid, **q.impact(sid, depth=args.depth),
                             "flows": q.flows_to(sid, max_depth=args.flow_depth)}
                            for sid in ids]}
    if args.kind == "communities":
        return {"kind": "communities", "target": graph.target,
                "communities": Query(graph).communities()}
    if args.kind == "flows":
        # the markdown form lists entry points when no symbol is given; same here.
        q = Query(graph)
        if not args.symbol:
            return {"kind": "flows", "target": graph.target,
                    "entry_points": q.entry_points()}
        ids = q.impact_targets(args.symbol)
        if not ids:
            raise SystemExit(f"error: symbol not found: {args.symbol}")
        return {"kind": "flows", "target": graph.target, "symbol": args.symbol,
                "matched": ids,
                "flows": [{"id": sid, **q.flow(sid, max_depth=args.depth)} for sid in ids]}
    if args.kind == "dead-code":
        from codemap.serve.audit import build_dead_code, load_dead_code_whitelist
        root = getattr(args, "source_root", None) or os.getcwd()
        whitelist, wl_error = load_dead_code_whitelist(root)
        return build_dead_code(Query(graph), whitelist=whitelist,
                               min_confidence=args.min_confidence,
                               whitelist_error=wl_error, public=args.public)
    if args.kind == "api-surface":
        from codemap.serve.api_surface import build_api_surface
        return build_api_surface(graph)
    if args.kind == "dependencies":
        from codemap.serve.audit import build_dependencies
        return build_dependencies(Query(graph))
    if args.kind == "behavior":
        from codemap.serve.audit import build_behavior
        return build_behavior(Query(graph))
    if args.kind == "architecture":
        from codemap.serve.architecture import build_architecture
        return {"kind": "architecture", "target": graph.target,
                **build_architecture(Query(graph))}
    raise SystemExit(f"error: no json form for report kind {args.kind!r}")


def _cmd_export(args) -> int:
    q = Query(_graph_from(args))
    if args.kind == "rag":
        _emit(render_rag(q), args.out)
    elif args.kind == "mermaid":
        _emit(render_mermaid(q, args.mkind, scope=args.scope, root=args.root,
                             depth=args.depth), args.out)
    elif args.kind == "vault":
        if not args.out:
            raise SystemExit("error: export vault needs -o <dir>")
        _write_vault(build_vault(q), args.out)
        print(args.out)
    elif args.kind == "docs":
        from codemap.serve.livingdocs import render_docs
        _emit(render_docs(q), args.out)
    elif args.kind == "scip":
        if not args.out:
            raise SystemExit("error: export scip needs -o <file> (binary output)")
        from codemap.serve.scip import build_scip, write_scip
        from codemap import __version__
        index = build_scip(
            q,
            project_root=args.project_root or os.getcwd(),
            package=args.package,
            version=args.package_version,
            tool_version=__version__,
        )
        Path(args.out).write_bytes(write_scip(index))
        print(f"{args.out} ({len(index.documents)} documents)")
    elif args.kind == "ctags":
        from codemap.serve.ctags import build_ctags
        from codemap import __version__
        # --project-root doubles as the source root for /^…$/ pattern addresses;
        # if lines are unreadable, build_ctags falls back to line-number addresses.
        _emit(build_ctags(q, source_root=args.project_root or os.getcwd(),
                          tool_version=__version__), args.out)
    return 0


def _cmd_review(args) -> int:
    """Change-set review from a unified diff → what to review (M15/F17)."""
    from codemap.serve.review import build_review, parse_unified_diff, render_review
    text = (sys.stdin.read() if args.diff in (None, "-")
            else Path(args.diff).read_text(encoding="utf-8"))
    hunks = parse_unified_diff(text)
    q = Query(_graph_from(args))
    base = store.load(args.base) if getattr(args, "base", None) else None
    if args.format == "json":
        print(json.dumps(build_review(q, hunks=hunks, base_graph=base), indent=2, sort_keys=True))
    else:
        print(render_review(q, hunks=hunks, base_graph=base), end="")
    # R1-C87 D3: Python files in the diff and none of them in the graph is not "nothing
    # touched" — it is a diff this graph cannot review.
    from codemap.serve.review import place_files
    pl = place_files(q, [h["file"] for h in hunks])
    if pl["unplaced"] and not pl["placed"]:
        print(f"error: none of the {len(pl['unplaced'])} Python file(s) in the diff is in this "
              "graph — nothing was reviewed (check the diff's path base or the graph's roots)",
              file=sys.stderr)
        return 2
    return 0


def _cmd_refresh(args) -> int:
    """Rebuild a graph from the recipe recorded beside it at build time (M18)."""
    from codemap.freshness import read_meta
    meta = read_meta(args.graph)
    if not meta or not meta.get("argv"):
        what = "no graph" if not os.path.exists(args.graph) else "no rebuild recipe"
        raise SystemExit(
            f"error: {what} at {args.graph} — `refresh` repeats a recorded build; make the first one with "
            f"`codemap build <package> -o {args.graph}`")
    problem = _recipe_problem(meta, args.graph)
    if problem:
        raise SystemExit(f"error: the recorded recipe beside {args.graph} is not repeated — {problem}; "
                         f"rebuild by hand with `codemap build <package> -o {args.graph}`")
    cwd = meta.get("cwd")
    if cwd:
        os.chdir(cwd)  # recorded argv may use paths relative to the build cwd; _recipe_problem checked from it
    print(f"rebuilding {args.graph} …", file=sys.stderr)
    return main(meta["argv"])


def _recipe_problem(meta: dict, graph: str) -> str | None:
    """Why a sidecar's ``argv`` is not a rebuild of ``graph`` (R1-C125, R1-C134): `refresh` repeats it as a command,
    and the sidecar is a file anyone can edit. Only `build`, writing back to this same graph, is repeated.

    The recipe is read by the very parser that will run it — a repeated `-o`, an abbreviated `--ou`, an attached
    `-oX` mean to the check what they mean to `build` — and from the working directory it will run in.
    """
    import contextlib
    import io
    argv = meta.get("argv")
    if not isinstance(argv, list) or not argv or not all(isinstance(a, str) for a in argv):
        return "it is not a list of arguments"
    if argv[0] != "build":
        return f"it runs `{argv[0]}`, not `build`"
    try:
        with contextlib.redirect_stderr(io.StringIO()) as err:
            args = build_parser().parse_args(argv)
    except SystemExit:
        last = err.getvalue().strip().splitlines()
        return f"`build` does not take it ({last[-1] if last else 'unparsable'})"
    if args.command != "build":
        return f"it runs `{args.command}`, not `build`"
    if args.recipe_output:
        return "a published rebuild recipe cannot redirect its own recorded output"
    if not args.out:
        return "it writes no graph file"
    cwd = meta.get("cwd")
    if cwd is not None and not (isinstance(cwd, str) and os.path.isdir(cwd)):
        return f"its working directory {cwd!r} is not a directory here"
    if (Path(cwd or os.getcwd()) / args.out).resolve() != Path(graph).resolve():
        return f"it writes {args.out!r}, not this graph"
    return None


def _cmd_route(args) -> int:
    """Route a capability question to an opt-in external tool (DESIGN §13.1).

    Capability-first: the tool is picked from the registry by capability, gated on
    opt-in (codemap.toml) + install. A non-commercial tool's licensing notice is
    shown once (unless acknowledged in config). The answer is forwarded as-is —
    it never enters the graph.
    """
    from codemap.integrations import load_config, resolve
    cfg = load_config(args.root)
    integ = resolve(args.capability, config=cfg, root=args.root)
    if integ is None:
        # R1-C27: telling a user to enable a tool in codemap.toml is bad advice when they
        # already did and the file has a typo — name the read failure instead.
        if cfg.error:
            raise SystemExit(
                f"error: no tool provides {args.capability!r}, and nothing could be "
                f"enabled: {cfg.error}")
        raise SystemExit(
            f"error: no enabled + installed tool provides {args.capability!r}. "
            f"Enable one in codemap.toml [integrations].enabled and install it.")
    notice = integ.disclaimer()  # §13.1 п.3 — worded on use, not reselling
    if notice and not cfg.is_acknowledged(integ.name):
        print(notice, file=sys.stderr)
    answer = integ.route(args.capability, args.question)
    print(json.dumps(answer.to_dict(), ensure_ascii=False, indent=2))
    return 0


def _cmd_semantic(args) -> int:
    """Semantic search via an opt-in adapter, enriched to codemap symbols (R1-C16).

    Resolves an installed + opted-in ADAPTER providing `semantic-search` (cocoindex
    today), runs it in `--root`, and resolves each fuzzy hit to the exact codemap
    symbol at that location. `--root` is the repo the tool's index was built in (and
    where file paths resolve); it defaults to cwd. The core needs no adapter — with
    none enabled+installed this prints an actionable hint, never crashes.
    """
    from codemap.serve.limits import limit_footer
    from codemap.serve.semantic import semantic_search
    q = Query(_graph_from(args))
    result = semantic_search(q, args.query, root=args.root, limit=args.limit)
    if args.format == "json":
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    if not result["resolver"]:
        raise SystemExit(
            "error: no enabled + installed adapter provides 'semantic-search'. "
            "Install one (e.g. `uv tool install 'cocoindex-code[full]'` + `ccc index`) "
            "and enable it in codemap.toml [integrations].enabled. "
            "For a router-only tool (e.g. gitnexus), use `codemap route semantic-search`.")
    if result["disclaimer"]:
        print(result["disclaimer"], file=sys.stderr)
    print(f"# semantic: {args.query!r}  (via {result['resolver']})")
    if not result["hits"]:
        print("_no hits._")
        return 0
    for h in result["hits"]:
        sym = h["symbol"] or f"(unresolved) {h['file']}"
        lines = h["lines"]
        print(f"  {h['score']:.3f}  {sym}  [{h['file']}:{lines[0]}-{lines[1]}]")
    footer = limit_footer(result.get("limit"))  # R1-C28: say when a page is only a page
    if footer:
        print(f"\n{footer}")
    return 0


def _cmd_pack(args) -> int:
    """Token-budgeted context pack — most relevant graph slice under N tokens (R1-C6)."""
    from codemap.serve.pack import build_pack, render_payload
    seeds = tuple(args.seed or ())
    if args.direction and not seeds:  # before any build: a usage error costs nothing
        print("codemap pack: --direction needs --seed — the global rank walks from no "
              "seed", file=sys.stderr)
        return 2
    q = Query(_graph_from(args))
    p = build_pack(q, budget=args.budget, seeds=seeds, direction=args.direction)
    if args.format == "json":
        print(json.dumps(p, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print(render_payload(p, target=q.graph.target, seeds=seeds), end="")
    # No seed resolved → a refusal, not an empty pack: exit 1, as `query` does on an
    # unknown name (pack honesty).
    return 1 if "error" in p else 0


def _check_exit(violations, currency: dict | None, allow_stale: bool) -> int:
    """2 on a violation, or on a graph behind its source unless ``--allow-stale`` (R1-C70)."""
    behind = currency is not None and currency.get("status") == "behind"
    return 2 if (violations or (behind and not allow_stale)) else 0


def _cmd_check(args) -> int:
    """Enforce the [architecture] contract → exit 2 on any violation (R1-C3).

    The CI gate: reads codemap.toml [architecture] under --root, evaluates every
    rule against the graph, prints the report, and exits non-zero if the contract
    is broken (2 = violations) so a pipeline can fail on it. An empty/absent
    contract is a no-op success unless --require-contract is set. A contract that
    could not be *read* is also 2 (R1-C27) — see below.
    """
    from codemap.arch import check_contract, load_contract
    from codemap.serve.check import render_check
    q = Query(_graph_from(args))
    contract = load_contract(args.root)
    # R1-C70: a graph read from disk may be behind the tree it is about to be judged as.
    currency = None
    if getattr(args, "graph", None) and not getattr(args, "build", None):
        from codemap.serve.currency import graph_currency
        currency = graph_currency(args.graph, (q.graph.provenance or {}).get("scope_id"))
    allow_stale = getattr(args, "allow_stale", False)
    # R1-C27: check `error` before anything else. A malformed codemap.toml used to be
    # indistinguishable from an absent one, so removing a single `]` turned a gate that
    # reported 14 violations into exit 0. Exit 2 — the same code as a violation, not a new
    # one: the status answers "may the pipeline proceed?" (no, either way), and a new code
    # would sort an unreadable contract into the success branch of every `if rc == 2` that
    # already exists in someone's pipeline.
    kw = {"currency": currency, "allow_stale": allow_stale}
    if contract.error:
        _emit_answer(render_check(q, contract, [], **kw))
        return 2
    if contract.is_empty() and args.require_contract:
        _emit_answer(render_check(q, contract, [], **kw))
        raise SystemExit("error: no [architecture] contract found (--require-contract)")
    violations = check_contract(q, contract)
    _emit_answer(render_check(q, contract, violations, **kw))
    rc = _check_exit(violations, currency, allow_stale)
    # R1-C127: `unknown` passes by design (R1-C70: "I cannot tell" is not "behind"); a strict gate can refuse it.
    if getattr(args, "require_current", False) and currency is not None and currency.get("status") != "current":
        why = currency.get("reason") or f"{currency.get('status')}"
        print(f"error: the graph is not known to match its source tree ({why}) — --require-current accepts "
              "only a graph checked current, or one built in this run (--build)", file=sys.stderr)
        return 2
    return rc


def _cmd_advise(args) -> int:
    """R1-C110: `codemap advise` — the lab's tool expertise; design ``docs/design/advise.md``."""
    import json as _json
    from pathlib import Path as _P

    from codemap.advise import answer, detect_languages, load
    from codemap.advise.render import answer_md, matrix_md
    if args.refresh:
        from codemap.advise.refresh import refresh
        r = refresh(args.source)
        if args.format == "json":
            print(_json.dumps(r, indent=2, sort_keys=True))
        elif r["updated"]:
            print(f"refreshed from {r['from']}: catalog as of {r['after']['as_of']} "
                  f"(was {r['before']['as_of']}) → {r['cache']}")
        else:
            print(f"not refreshed: {r['reason']}. Serving the catalog as of {r['before']['as_of']}.")
        return 0
    cat = load()
    if args.matrix:
        print(matrix_md(cat), end="")
        return 0
    langs = list(args.lang)
    detected = None
    if args.root:
        detected = detect_languages(_P(args.root))
        langs += [x for x in detected if x != "python" and x not in langs]
    req = {"need": args.need, "tool": args.tool, "languages": langs or None,
           "news_days": args.days if args.news else None}
    a = answer(req, cat)
    if detected is not None:
        a["detected_languages"] = detected
    if args.format == "json":
        print(_json.dumps(a, indent=2, sort_keys=True, ensure_ascii=False))
    else:
        text = answer_md(a)
        if detected is not None:
            outside = {k: v for k, v in detected.items() if k != "python"}
            head = ("Languages under the root: " + ", ".join(f"{k} {v}" for k, v in sorted(
                detected.items(), key=lambda x: -x[1])) + ". " + (
                "codemap reads only the Python; the rows below are filtered to these languages."
                if outside else "Only Python: codemap reads all of it."))
            text = head + "\n\n" + text
        print(text, end="")
    return 1 if a.get("error") else 0


def _cmd_devkit(args) -> int:
    """R1-C108: `codemap devkit …` — design ``docs/design/devkit.md``.

    R1-C121: a refused state or path argument is exit 2 with the reason, before anything is written or run.
    """
    from codemap.devkit.state import StateError
    try:
        return _devkit_dispatch(args)
    except StateError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


def _devkit_dispatch(args) -> int:
    from pathlib import Path as _P
    root = _P(args.root)
    cmd = args.devkit_cmd
    if cmd == "init":
        from codemap.devkit.install import init
        return init(root, package=args.package, consumers=args.consumer, docs=args.docs,
                    agents_file=args.agents_file, claude_hooks=args.claude_hooks, codex=args.codex,
                    ci=args.ci, hook=args.hook, build=args.build, ratchet=args.ratchet,
                    dry_run=args.dry_run, force=args.force, agents_lang=args.agents_lang)
    if cmd == "update":
        from codemap.devkit.install import update
        return update(root, force=args.force, repin=args.repin, dry_run=args.dry_run,
                      agents_file=args.agents_file, agents_lang=args.agents_lang)
    if cmd == "status":
        from codemap.devkit.install import status
        return status(root, args.format)
    if cmd == "ratchet":
        return _devkit_ratchet(root, args)
    if cmd == "brief":
        from codemap.devkit.hooks import brief
        return brief(root.resolve())
    if cmd == "touched":
        from codemap.devkit.hooks import touched
        return touched(root.resolve())
    if cmd == "index":
        from codemap.devkit.hooks import index
        return index(root.resolve(), args.graph)
    if cmd == "usage":
        import json as _json

        if args.source == "codex":
            from codemap.devkit import usage_codex
            d = _P(args.transcripts) if args.transcripts else usage_codex.transcripts_dir()
            r = usage_codex.count(d, args.days, root)
            render = usage_codex.render
        else:
            from codemap.devkit import usage
            d = _P(args.transcripts) if args.transcripts else usage.transcripts_dir(root)
            r = usage.count(d, args.days)
            render = usage.render
        print(_json.dumps(r, indent=2, sort_keys=True) if args.format == "json" else render(r), end="")
        return 0
    raise SystemExit(f"error: unknown devkit command {cmd}")


def _devkit_ratchet(root, args) -> int:
    from codemap.arch import layer_pairs
    from codemap.devkit.ratchet import RatchetError, edit_region
    from codemap.devkit.state import load_state
    st = load_state(root) or {}
    graph = args.graph or str(root / st.get("graph", ".codemap/graph.json"))
    from codemap.devkit.install import graph_unfit
    unfit = graph_unfit(root, Path(graph))
    if unfit:
        print(f"error: {unfit}; rebuild it with the pinned codemap, then run this again", file=sys.stderr)
        return 2
    q = Query(store.load(graph))
    used = sorted(layer_pairs(q))
    try:
        res = edit_region(root, used, tighten=args.tighten, dry_run=args.dry_run)
    except RatchetError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    from codemap.devkit.ratchet import edit_cycles_region, has_cycles_region, tangles_now
    if getattr(args, "cycles", False) or has_cycles_region(root):
        try:
            cres = edit_cycles_region(root, tangles_now(q), tighten=args.tighten, dry_run=args.dry_run)
        except RatchetError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        verb_c = "would change" if args.dry_run else "changed"
        if cres.created_region:
            n = sum(len(v) for v in cres.added.values())
            print(f"codemap.toml {verb_c}: known-cycles region written — {n} cycle group(s) known as of this graph.")
        for key, groups in cres.removed.items():
            for g in groups:
                print(f"  - {key}: ({', '.join(sorted(g))})   (no cycle inside it any more)")
        if not cres.created_region:
            for key, groups in cres.added.items():
                for g in groups:
                    print(f"  + {key}: ({', '.join(sorted(g))})")
            if cres.added:
                print("  Adding a cycle group accepts that coupling: say why in a comment, or break the cycle.")
    verb = "would change" if args.dry_run else "changed"
    if not res.added and not res.removed:
        print(f"codemap.toml: the `allowed` region already matches the graph ({len(used)} pair(s) used).")
        return 0
    print(f"codemap.toml {verb}: {len(res.added)} pair(s) added, {len(res.removed)} removed "
          f"({len(used)} pair(s) used by the graph).")
    for a, b in res.removed:
        print(f"  - {a} → {b}   (no import uses it any more)")
    for a, b in res.added:
        print(f"  + {a} → {b}")
    if res.added and not res.created_region:
        print("  Adding pairs weakens the gate: each one is a dependency the gate will no longer flag. "
              "Give each a reason comment, or remove the import instead.")
    return 0


def _cmd_diff(args) -> int:
    """Two-graph API diff → added/removed/changed + breaking-change (R1-C5).

    Renders the public-API delta between two graph.json snapshots. With
    ``--exit-code`` it behaves like a release gate: exit 1 when any breaking
    change (a removed public symbol or an incompatible signature change) is found.
    """
    from codemap.provenance import comparability
    from codemap.serve.apidiff import build_apidiff, render_apidiff
    old, new = store.load(args.old), store.load(args.new)
    # R1-C25/D4: two graphs built by different tools are a before/after of the *tool*,
    # not of the code. Never a refusal — comparing across an upgrade is legitimate; what
    # was missing is being told, since a clean "no breaking changes" reads as proof.
    cmp = comparability(old.provenance, new.provenance, old_graph=old, new_graph=new)
    if not cmp["comparable"]:
        for line in cmp["differences"]:
            print(f"[warning] {line}", file=sys.stderr)
        print(f"[warning] differences below may be tool changes, not code changes "
              f"(old: {cmp['old']} | new: {cmp['new']})", file=sys.stderr)
    for caveat in cmp.get("caveats") or ():
        print(f"[note] {caveat}", file=sys.stderr)
    print(render_apidiff(old, new), end="")
    if args.exit_code and not build_apidiff(old, new)["ok"]:
        return 1
    return 0


def _cmd_serve(args) -> int:
    """Load the graph once, then serve it warm (M3.1).

    Default transport is line-delimited JSON over stdio; ``--mcp`` serves the same
    ops over the Model Context Protocol instead (needs the optional `mcp` extra).
    """
    if not args.watch:
        if args.keep_alive:
            print("error: serve --keep-alive requires --watch", file=sys.stderr)
            return 2
        return _serve(args)
    if _invalid_watch_interval(args):
        return 2
    # Explicit argv means an embedding caller owns the Python process.
    owner = _watch_owner(args) if getattr(args, "_cli_process", False) else None
    if not owner:
        return _serve(args)

    import threading
    done = threading.Event()

    def guard() -> None:
        # Both transports can block indefinitely reading stdin. Only the CLI
        # reader can abandon the process this way: it has nothing to publish.
        while not done.wait(0.2):
            if not owner.alive():
                os._exit(0)

    monitor = threading.Thread(target=guard, name="codemap-owner", daemon=True)
    monitor.start()
    try:
        return _serve(args)
    finally:
        done.set()
        monitor.join()


def _serve(args) -> int:
    from codemap.serve.session import Session
    graph, mtime = _graph_from(args, snapshot=True)
    session = Session(graph, source_root=args.source_root, served_mtime=mtime,
                      graph_path=getattr(args, "graph", None),
                      currency_ttl=getattr(args, "currency_ttl", 10.0))
    if getattr(args, "watch", False):
        _start_reload_watcher(session, args)
    if getattr(args, "mcp", False):
        from codemap.serve.mcp_server import build_mcp_server
        build_mcp_server(session).run("stdio")
        return 0
    from codemap.serve.server import serve_stdio
    return serve_stdio(session)


def _start_reload_watcher(session, args) -> bool:
    """Follow the graph file on a daemon thread and `reload` when it is rebuilt (M3.2).

    The artifact half of the auto-loop. Nothing is rebuilt here: extraction inside the
    resident process would compete with the queries it exists to answer, and a rebuild
    that crashed would take the server down with it. This thread only notices that the
    file moved and calls the existing `reload` op — so a server started by hand follows
    `codemap watch`, a CI rebuild, or a `codemap build` you typed yourself, identically.

    Logs to **stderr** only: stdout is the protocol.
    """
    import threading
    from codemap.watch import DebouncedPoller, mtime_probe

    if not getattr(args, "graph", None):
        print("[watch] --watch needs --graph <file>; a --build server has no artifact "
              "to follow — restart it to refresh", file=sys.stderr)
        return False

    def reload(_token) -> bool:
        env = session.handle({"op": "reload"})
        r = env.get("result", {})
        if r.get("reloaded"):
            print(f"[watch] reloaded {args.graph}: {r['before']['nodes']} → "
                  f"{r['after']['nodes']} node(s), "
                  f"{'changed' if r['changed'] else 'identical'}", file=sys.stderr)
            return True
        # Most likely a half-written file caught mid-rebuild. Returning False keeps the
        # new mtime pending, so the next tick tries again rather than leaving the server
        # answering from the old graph while believing it is current.
        print(f"[watch] reload failed, will retry: "
              f"{r.get('reason', env.get('error'))}", file=sys.stderr)
        return False

    from codemap.freshness import meta_path
    graph_probe, meta_probe = mtime_probe(args.graph), mtime_probe(meta_path(args.graph))
    poller = DebouncedPoller(lambda: (graph_probe(), meta_probe()), reload,
                             interval=args.interval, debounce=args.debounce)
    threading.Thread(target=poller.run, kwargs={"cycles": None},
                     name="codemap-watch", daemon=True).start()
    print(f"[watch] following {args.graph} (poll {args.interval}s, "
          f"debounce {args.debounce}s)", file=sys.stderr)
    return True


def _emit(text: str, out: str | None) -> None:
    if out:
        Path(out).write_text(text, encoding="utf-8")
        print(out)
    else:
        print(text, end="")


def _write_vault(files: dict[str, str], out_dir: str) -> None:
    """R1-C125: note names come from node ids; none may land outside the vault directory."""
    base = Path(out_dir).resolve()
    for rel in files:
        if not (base / rel).resolve().is_relative_to(base):
            raise SystemExit(f"error: vault note {rel!r} would be written outside {base}; nothing written")
    for rel, content in files.items():
        path = base / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")


def _add_poll_options(p, *, debounce: float, debounce_help: str) -> None:
    """Shared knobs for both halves of the watch loop (M3.2).

    Polling, not native file events — that would be a dependency. On the source side the
    cost is one `resolve_scope` per interval (every in-scope file read and hashed): ~50 ms
    for a 292-file, 4.7 MB tree, so ~5% of a core at the default. Raise `--interval` on a
    large tree. On the artifact side a poll is a single `stat`.

    The two halves want *different* debounces, which is why it is a parameter: a source
    tree is edited in bursts, an artifact is written once.
    """
    p.add_argument("--keep-alive", action="store_true",
                   help="Keep watching after the launching parent exits (POSIX). "
                        "Does not daemonize or ignore server EOF.")
    p.add_argument("--interval", type=float, default=1.0,
                   help="Seconds between polls (default: 1.0).")
    p.add_argument("--debounce", type=float, default=debounce, help=debounce_help)
    p.add_argument("--quick-debounce", type=float, default=0.3,
                   help="Shorter quiet window for a change of at most two files — one "
                        "save, or a module and its test (default: 0.3). A flat window "
                        "taxes the common case for the burst that rarely happens.")


def _add_source(p) -> None:
    p.add_argument("--graph", help="Read an existing graph.json.")
    p.add_argument("--build", help="Build fresh from this package path.")
    p.add_argument("--deep", action="store_true",
                   help="Deep call resolution via jedi (richer, ~1 min; default fast).")


def version_line() -> str:
    """``codemap 0.0.24 @abc1234 · answer format 4 · schema 0.13`` (R1-C73).

    Built from ``provenance.tool_identity()`` — the identity every graph records as
    ``provenance.tool`` — so the CLI and the artifact cannot disagree. Commit and dirtiness
    appear only when known, as there; a missing distribution is said, never invented.
    """
    from codemap.model import ANSWER_FORMAT, SCHEMA_VERSION
    from codemap.provenance import tool_identity
    t = tool_identity()
    head = f"codemap {t['version']}" if t.get("version") else \
        "codemap version unknown (not installed as a distribution)"
    if t.get("commit"):
        head += f" @{t['commit']}"
    if t.get("dirty"):
        head += " (dirty)"
    return f"{head} · answer format {ANSWER_FORMAT} · schema {SCHEMA_VERSION}"


class _VersionAction(argparse.Action):
    """``--version``, computed only when asked: ``tool_identity()`` calls git (design D1)."""

    def __init__(self, option_strings, dest=argparse.SUPPRESS, default=argparse.SUPPRESS,
                 help="Print the installed version, the answer format and the graph schema, then exit."):
        super().__init__(option_strings=option_strings, dest=dest, default=default, nargs=0,
                         help=help)

    def __call__(self, parser, namespace, values, option_string=None):
        print(version_line())
        parser.exit(0)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="codemap", description="Static code-graph builder.")
    p.add_argument("--version", action=_VersionAction)
    sub = p.add_subparsers(dest="command", required=True)

    b = sub.add_parser("build", help="Build the canonical graph from a package path.")
    b.add_argument("path", help="Path to the package directory (holds __init__.py). Its "
                                "directory name is the package name every node id starts "
                                "with — a copy under another name answers to that name.")
    b.add_argument("-o", "--out", help="Write graph.json here (default: stdout JSON).")
    b.add_argument("--recipe-output", help=argparse.SUPPRESS)
    b.add_argument("--deep", action="store_true",
                   help="Deep call resolution via jedi (richer, ~1 min; default fast).")
    b.add_argument("--consumer", action="append", metavar="PATH",
                   help="Repo-scope: extra root that USES the core (tests/, examples/, "
                        "scripts/). Repeatable. Adds inbound refs for impact analysis.")
    b.add_argument("--docs", action="append", metavar="PATH",
                   help="Repo-scope: docs root (*.md) → doc nodes + references. Repeatable.")
    b.add_argument("--mode", choices=["thin", "full"], default="thin",
                   help="Consumer granularity: thin=per-file (default), full=per-function.")
    b.add_argument("--incremental", action="store_true",
                   help="Reuse an existing --out graph + its scope sidecar: recompute "
                        "only changed modules (R1-C9). Byte-identical to a full build on "
                        "the fast tier; on --deep it carries the earlier build's jedi "
                        "sample forward (docs/incremental.md). Much faster on --deep. "
                        "With --consumer/--docs the core is updated and the consumer and "
                        "doc scans rerun in full (R1-C86).")
    b.add_argument("--repeat", type=int, default=1, metavar="N",
                   help="--deep only: run the jedi layer N times and union the samples. "
                        "One deep build is one sample (a real edge was present in 75%% "
                        "of single builds, measured); an edge seen in fewer than N runs "
                        "carries extras.seen, provenance.samples records N. Costs N× the "
                        "jedi time, in parallel. With --incremental N becomes a property "
                        "of the chain: a different N restarts it from a full build.")
    b.set_defaults(func=_cmd_build)

    dr = sub.add_parser("doctor", help="Probe griffe and jedi with a question whose answer is "
                                       "known; exit 1 if one is absent or answers wrongly.")
    dr.add_argument("--json", action="store_true", help="Structured report instead of text.")
    dr.set_defaults(func=_cmd_doctor)

    sc = sub.add_parser("scope", help="Resolve the input scope manifest (scope_id + profile), or --diff two.")
    sc.add_argument("path", nargs="?", help="Package/dir to scope (like build's path).")
    sc.add_argument("--consumer", action="append", metavar="PATH",
                    help="Extra consumer root (tests/examples/scripts). Repeatable.")
    sc.add_argument("--docs", action="append", metavar="PATH", help="Docs root. Repeatable.")
    sc.add_argument("--no-git", action="store_true",
                    help="Force filesystem enumeration instead of git ls-files.")
    sc.add_argument("--diff", nargs=2, metavar=("A", "B"),
                    help="Diff two scopes: each is a <graph>.meta.json (or a manifest JSON).")
    sc.add_argument("--json", action="store_true", help="Full manifest as JSON (default: summary).")
    sc.set_defaults(func=_cmd_scope)

    q = sub.add_parser("query", help="Look up a symbol: where defined, deps both ways.")
    q.add_argument("name", help="Short symbol name (e.g. analyze_zones).")
    _add_source(q)
    q.add_argument("--format", choices=["json", "text"], default="json")
    q.set_defaults(func=_cmd_query)

    t = sub.add_parser("tests", help="Which tests exercise a symbol (or --covers: the "
                                     "inverse). Needs a repo-scoped graph.")
    t.add_argument("name", help="Symbol (short or full), or a test id with --covers.")
    _add_source(t)
    t.add_argument("--covers", action="store_true",
                   help="Inverse: what does this test reach.")
    t.add_argument("--depth", type=int, default=3,
                   help="Hops to search back. Beyond 3 the answer is low-confidence "
                        "(measured: precision 1.00 at 3 hops, 0.33 at 5).")
    t.add_argument("--cap", type=int, default=25, help="Max tests listed (default 25).")
    t.add_argument("--all-bands", action="store_true",
                   help="List every band within --depth, not only the nearest (R1-C80).")
    t.add_argument("--format", choices=["text", "json"], default="text")
    t.add_argument("--source-root", metavar="DIR",
                   help="Directory the graph's paths are relative to on this machine, for the "
                        "printed pytest line (default: the build's own, else the current one).")
    t.set_defaults(func=_cmd_tests)

    r = sub.add_parser("report", help="Render a report over the graph.")
    r.add_argument("kind", choices=_REPORT_KINDS)
    _add_source(r)
    r.add_argument("--symbol", help="Symbol for `report impact` (short or full name).")
    r.add_argument("--depth", type=int, default=2,
                   help="report impact: transitive BFS depth (default 2).")
    r.add_argument("--flow-depth", type=int, default=5,
                   help="report impact: how many call steps a flow may take to reach "
                        "the symbol (default 5, same as `report flows`).")
    r.add_argument("--min-confidence", choices=["low", "medium", "high"], default=None,
                   help="report dead-code: only show candidates at/above this confidence.")
    r.add_argument("--public", action="store_true",
                   help="report dead-code: also list public module-level functions with no inbound edge "
                        "(dead in an application; in a library they may be external API).")
    r.add_argument("--format", choices=["markdown", "json"], default="markdown")
    r.add_argument("--source-root", metavar="DIR",
                   help="Where codemap.toml is read for `dead-code` (default: current dir).")
    r.set_defaults(func=_cmd_report)

    e = sub.add_parser("export", help="Export a view: rag (JSONL) | vault | mermaid | scip | ctags | docs.")
    e.add_argument("kind", choices=["rag", "vault", "mermaid", "scip", "ctags", "docs"])
    _add_source(e)
    e.add_argument("-o", "--out", help="Output file (rag/mermaid/scip/ctags) or dir (vault).")
    e.add_argument("--mkind", choices=["class", "deps", "calls"], default="class",
                   help="mermaid diagram kind (default: class).")
    e.add_argument("--scope", help="mermaid class/deps: restrict to this id-prefix.")
    e.add_argument("--root", help="mermaid calls: root symbol.")
    e.add_argument("--depth", type=int, default=2, help="mermaid calls: BFS depth.")
    e.add_argument("--project-root", help="scip/ctags: filesystem root the paths are relative to "
                                          "(default: cwd). SCIP writes it as project_root URI; "
                                          "ctags reads source lines from it for /^…$/ addresses.")
    e.add_argument("--package", help="scip: package name in symbol strings (default: graph target).")
    e.add_argument("--package-version", default=".",
                   help="scip: package version in symbol strings (default: '.' — unversioned).")
    e.set_defaults(func=_cmd_export)

    rv = sub.add_parser("review", help="Change-set review from a unified diff → what to review.")
    rv.add_argument("diff", nargs="?", default="-",
                    help="Unified-diff file (or '-'/omit for stdin, e.g. `git diff | codemap review`).")
    _add_source(rv)
    rv.add_argument("--base", help="Baseline graph.json to API-diff against (adds removed/"
                    "added/breaking symbols the hunks miss — R1-C5).")
    rv.add_argument("--format", choices=["markdown", "json"], default="markdown")
    rv.set_defaults(func=_cmd_review)

    s = sub.add_parser("serve", help="Warm resident process: JSON (or MCP) over stdin/stdout.")
    _add_source(s)
    s.add_argument("--source-root", help="Base dir for the `source` op to read files "
                                         "(node paths are repo-relative; default: cwd).")
    s.add_argument("--currency-ttl", type=float, default=10.0, metavar="SECONDS",
                   help="How long a check of the graph against the source tree is reused "
                        "in answers (`currency`, R1-C85); 0 checks on every call. Default 10.")
    s.add_argument("--mcp", action="store_true",
                   help="Serve over the Model Context Protocol instead of JSON "
                        "(needs the optional 'mcp' extra: pip install 'codemap[mcp]').")
    s.add_argument("--watch", action="store_true",
                   help="Follow --graph on disk and `reload` when it is rebuilt (M3.2), "
                        "so answers stop coming from the startup snapshot. Pair with "
                        "`codemap watch` for the full source→answer loop.")
    _add_poll_options(
        s, debounce=0.5,
        debounce_help="Seconds of quiet before reloading (default: 0.5). Short on "
                      "purpose: an artifact is written once, so this only guards against "
                      "catching it mid-write — and a failed read is retried, not "
                      "mistaken for success.")
    s.set_defaults(func=_cmd_serve)

    w = sub.add_parser("watch", help="Watch the source tree and keep a graph current "
                                     "by incremental rebuild (M3.2).")
    w.add_argument("path", help="Path to the package directory (as for `build`).")
    w.add_argument("-o", "--out", required=True,
                   help="Graph to keep current (built first if it does not exist).")
    w.add_argument("--deep", action="store_true",
                   help="Deep call resolution via jedi. Incremental rebuild is what "
                        "makes this affordable in a loop (R1-C9).")
    w.add_argument("--consumer", action="append", metavar="PATH",
                   help="Repo-scope consumer root (tests/, examples/…). Repeatable. "
                        "Note: repo-scoped builds are full, not incremental.")
    w.add_argument("--docs", action="append", metavar="PATH", help="Docs root. Repeatable.")
    w.add_argument("--mode", choices=["thin", "full"], default="thin",
                   help="Consumer granularity (as for `build`).")
    w.add_argument("--repeat", type=int, default=1, metavar="N",
                   help="--deep only: sample the jedi layer N times on every build this "
                        "loop makes — base, fallback and each tick's recompute (R1-C47). "
                        "Measured: an incremental chain's misses come from single samples, "
                        "not from age.")
    w.add_argument("--cycles", type=int, default=None,
                   help="Stop after N polls instead of running forever (CI / testing).")
    _add_poll_options(
        w, debounce=2.0,
        debounce_help="Seconds of quiet before rebuilding (default: 2.0), so a save "
                      "storm, a `git checkout` or a formatter sweep is one rebuild "
                      "rather than three hundred.")
    w.set_defaults(func=_cmd_watch)

    rf = sub.add_parser("refresh", help="Rebuild a graph from the recipe recorded at build time.")
    rf.add_argument("graph", help="Path to the graph.json to rebuild (needs its .meta.json sidecar).")
    rf.set_defaults(func=_cmd_refresh)

    rt = sub.add_parser("route", help="Forward a capability to an opt-in external tool (§13.1).")
    rt.add_argument("capability", help="Capability to route, e.g. semantic-search.")
    rt.add_argument("question", help="The query to forward to the tool.")
    rt.add_argument("--root", default=".",
                    help="Dir with codemap.toml + the target tree (default: cwd).")
    rt.set_defaults(func=_cmd_route)

    sm = sub.add_parser("semantic", help="Semantic search via an opt-in adapter, "
                                         "enriched to codemap symbols (R1-C16).")
    sm.add_argument("query", help="Natural-language query (e.g. 'detect swing pivots').")
    _add_source(sm)
    sm.add_argument("--root", default=".",
                    help="Repo the adapter's index was built in + where paths resolve "
                         "(also holds codemap.toml [integrations]); default: cwd.")
    sm.add_argument("--limit", type=int, default=10, help="Max hits (default: 10).")
    sm.add_argument("--format", choices=["markdown", "json"], default="markdown")
    sm.set_defaults(func=_cmd_semantic)

    pk = sub.add_parser("pack", help="Token-budgeted context pack: the most relevant "
                                     "graph slice under N tokens (R1-C6).")
    _add_source(pk)
    pk.add_argument("--budget", type=int, default=2000, help="Max tokens (default: 2000).")
    pk.add_argument("--seed", action="append", metavar="X",
                    help="Bias relevance to this symbol / file (repeatable). "
                         "Omit for global importance.")
    pk.add_argument("--direction", choices=["both", "uses"],
                    help="Which way a seeded walk runs: both (default) — what the seeds "
                         "use and what uses them; uses — only what they use.")
    pk.add_argument("--format", choices=["markdown", "json"], default="markdown")
    pk.set_defaults(func=_cmd_pack)

    df = sub.add_parser("diff", help="API diff two graph.json snapshots (added/removed/changed + breaking).")
    df.add_argument("old", help="Baseline graph.json (the 'before').")
    df.add_argument("new", help="Current graph.json (the 'after').")
    df.add_argument("--exit-code", action="store_true",
                    help="Exit 1 if any breaking change is found (release gate).")
    df.set_defaults(func=_cmd_diff)

    ck = sub.add_parser("check", help="Enforce the [architecture] contract (CI gate; exit 2 on violation).")
    _add_source(ck)
    ck.add_argument("--root", default=".",
                    help="Dir with codemap.toml holding [architecture] (default: cwd).")
    ck.add_argument("--require-contract", action="store_true",
                    help="Fail if no [architecture] contract is present (default: no-op success).")
    ck_stale = ck.add_mutually_exclusive_group()
    ck_stale.add_argument("--allow-stale", action="store_true",
                          help="With --graph: do not fail when the graph is behind its source tree "
                               "(R1-C70); the 'behind' line is still printed.")
    ck_stale.add_argument("--require-current", action="store_true",
                          help="With --graph: fail unless the graph is checked current — an unknown currency "
                               "(no provenance, roots not found) fails too (R1-C127).")
    ck.set_defaults(func=_cmd_check)

    # R1-C108: the devkit — adopt codemap in a repository and keep the adoption current.
    dk = sub.add_parser("devkit", help="Install, update and check codemap's adoption in a repository "
                                       "(agent rules, MCP, hooks, the ratchet contract).")
    dks = dk.add_subparsers(dest="devkit_cmd", required=True)
    di = dks.add_parser("init", help="First install into a repository (or `update` if already installed).")
    di.add_argument("--root", default=".", help="Repository root (default: cwd).")
    di.add_argument("--package", required=True, help="The package directory, relative to the root.")
    di.add_argument("--consumer", action="append", default=[],
                    help="Repo-scope root that uses the package (tests/, scripts/). Repeatable.")
    di.add_argument("--docs", action="append", default=[], help="Docs root (*.md). Repeatable.")
    di.add_argument("--agents-file", default=None,
                    help="File for the agent rules block (default: AGENTS.md, or CLAUDE.md when only it exists).")
    di.add_argument("--agents-lang", choices=["en", "ru"], default=None,
                    help="Language of the agent rules block (default: en).")
    di.add_argument("--claude-hooks", action="store_true",
                    help="Also install Claude Code hooks (SessionStart brief, PostToolUse touched).")
    di.add_argument("--codex", action="store_true", help="Also write the MCP entry in .codex/config.toml.")
    di.add_argument("--ci", choices=["github", "gitlab"], default=None, help="Also write a CI gate.")
    di.add_argument("--no-hook", dest="hook", action="store_false", help="Do not install the post-commit hook.")
    di.add_argument("--no-build", dest="build", action="store_false",
                    help="Do not build a graph now. The contract is written from an existing graph, if it was "
                         "built by this codemap and is not behind its tree; otherwise it is not written.")
    di.add_argument("--ratchet", action="store_true",
                    help="Add the `allowed` region to an existing `[architecture]` contract.")
    di.add_argument("--dry-run", action="store_true", help="Report what would change; write nothing.")
    di.add_argument("--force", action="store_true",
                    help="Overwrite hand-edited regions and foreign artifacts in the devkit's place.")
    du = dks.add_parser("update", help="Bring every managed artifact to the installed devkit version.")
    du.add_argument("--root", default=".")
    du.add_argument("--force", action="store_true")
    du.add_argument("--repin", action="store_true", help="Move the pin to the codemap running this command.")
    du.add_argument("--agents-file", default=None,
                    help="Move the agent rules block to this file (an untouched old block is removed).")
    du.add_argument("--agents-lang", choices=["en", "ru"], default=None,
                    help="Language of the agent rules block.")
    du.add_argument("--dry-run", action="store_true")
    dst = dks.add_parser("status", help="What is current, outdated, edited by hand or missing (exit 1 if any).")
    dst.add_argument("--root", default=".")
    dst.add_argument("--format", choices=["text", "json"], default="text")
    dr_ = dks.add_parser("ratchet", help="Write the contract's `allowed` region from the graph, "
                                         "or remove pairs nothing uses (--tighten).")
    dr_.add_argument("--root", default=".")
    dr_.add_argument("--graph", default=None, help="Graph to read (default: the devkit's, .codemap/graph.json).")
    dr_.add_argument("--tighten", action="store_true",
                     help="Remove allowed pairs no import uses any more, and known cycle groups with no cycle.")
    dr_.add_argument("--cycles", action="store_true",
                     help="Also write the known-cycles region (known_lazy_cycles, known_type_only_cycles): "
                          "the cycles of today pass, a new or grown one fails check. Once written, every "
                          "ratchet run updates it.")
    dr_.add_argument("--dry-run", action="store_true")
    db = dks.add_parser("brief", help="SessionStart hook: graph currency and the rule, as plain text.")
    db.add_argument("--root", default=".")
    dt = dks.add_parser("touched", help="PostToolUse hook: what depends on the edited module (stdin: hook JSON).")
    dt.add_argument("--root", default=".")
    dx = dks.add_parser("index", help="Write the per-module digest the hooks read.")
    dx.add_argument("--root", default=".")
    dx.add_argument("--graph", default=None)
    dus = dks.add_parser("usage", help="Count codemap MCP, codemap CLI and grep in local transcripts.")
    dus.add_argument("--source", choices=["claude", "codex"], default="claude",
                     help="Transcript format (default: claude).")
    dus.add_argument("--root", default=".")
    dus.add_argument("--days", type=int, default=7)
    dus.add_argument("--transcripts", default=None, help="Override the source's transcript directory.")
    dus.add_argument("--format", choices=["markdown", "json"], default="markdown")
    dk.set_defaults(func=_cmd_devkit)

    # R1-C110: the lab's verified expertise on other tools, for the needs codemap does not cover.
    ad = sub.add_parser("advise", help="What codemap covers for a need, and what the lab measured "
                                       "(or has only read) about other tools.")
    ad.add_argument("need", nargs="?", default=None,
                    help="A need id or free words (\"ts call graph\", duplicates). Omit for the overview.")
    ad.add_argument("--lang", action="append", default=[], help="Only needs for this language. Repeatable.")
    ad.add_argument("--root", default=None, help="Detect the languages under this directory and filter to them.")
    ad.add_argument("--tool", default=None, help="One tool: its claims, latest release seen, news.")
    ad.add_argument("--news", action="store_true", help="Add the feed's news.")
    ad.add_argument("--days", type=int, default=30, help="News window in days (with --news).")
    ad.add_argument("--refresh", action="store_true",
                    help="Fetch the lab's current catalog from main into the user cache (no codemap release needed).")
    ad.add_argument("--from", dest="source", default=None, help="Base URL for --refresh (default: the repository's main).")
    ad.add_argument("--matrix", action="store_true", help="Print research/matrix.md (the generated inventory).")
    ad.add_argument("--format", choices=["markdown", "json"], default="markdown")
    ad.set_defaults(func=_cmd_advise)

    return p


def main(argv: list[str] | None = None) -> int:
    raw = list(sys.argv[1:] if argv is None else argv)
    args = build_parser().parse_args(raw)
    args._cli_process = argv is None
    args._argv = raw  # M18: kept so `build` can record its own invocation (refresh)
    try:
        return args.func(args)
    except Exception as exc:  # noqa: BLE001 - CLI boundary: report, don't traceback
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
