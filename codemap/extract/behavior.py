"""Behavioral pass — best-effort call-graph + control skeleton (DESIGN §7, M4/M5).

griffe gives the API surface but not the call sites; this second pass parses the
same source files with the stdlib ``ast`` and adds a *bounded* behavioral layer:

- `calls` edges (caller function → internal callee), each labeled by how it was
  resolved (``extras.resolution``);
- per-function ``extras.calls`` coverage counts (out / resolved / external /
  unresolved / dynamic) so the graph reports its own honesty;
- per-function ``extras.control`` skeleton (branches / loops / try / generator /
  async) — structure, not semantics.

**Two tiers** (see gaps/ call_resolution_spike_2026-07-26 for the measurement):

- **fast** (default): stdlib ``ast`` name resolution — module / self / imported.
  Sub-second, zero heavy deps, deterministic. Leaves local-variable calls
  (``result.data``, ``fig.write_html``) ``unresolved`` on purpose — resolving them
  needs type inference. ~19% of call-sites on bquant.
- **deep** (``deep=True``, jedi): local-variable type inference cracks the tail
  ``self.*`` → ~99%, ``x.foo()`` on locals → new edges. ~28% on bquant; ~1 min
  build. Python's dynamism caps even this — the remainder is genuinely undecidable.
"""

from __future__ import annotations

import ast
import math
from pathlib import Path

import griffe

from codemap.extract.gsource import (NESTED_IMPORT_HINT, LayoutBinding, bind_import,
                                     flat_known_modules, flat_resolve, module_file,
                                     module_imports, qualify_target, scope_imports,
                                     source_bindings)
from codemap.extract.literal_getattr import LiteralGetattr
from codemap.model import BEHAVIOR_CALL_RES, RESOLUTIONS, Edge

_BUILTINS = set(vars(__import__("builtins")))
_SKIP_RECEIVERS = {"self", "cls", "super"}

# Halstead operators are the AST operator-symbol node families (radon's scheme):
# arithmetic/bitwise ``ast.operator``, unary ``ast.unaryop``, boolean ``ast.boolop``,
# comparison ``ast.cmpop``. Operands are names and literal constants.
_OPERATOR_NODES = (ast.operator, ast.unaryop, ast.boolop, ast.cmpop)


def add_behavior(graph, griffe_root, target_pkg: str, *, deep: bool = False,
                 search_path=None, only=None) -> None:
    """Augment ``graph`` (built by the griffe pass) with the behavioral layer.

    ``deep=True`` swaps the ast name-resolver for jedi type inference on calls
    (``search_path`` is the dir containing the package, used as the jedi project).
    ``only`` (a set of module paths) restricts the pass to those modules — the
    incremental hook (R1-C9): the caller reuses the old graph's edges/extras for the
    modules left out. When ``None`` (default) every module is processed.
    """
    modules = _index_modules(griffe_root)
    # R1-C21 flat-layout sibling lookup — empty, so it never fires, in a core that imports
    # itself by name (R1-C72): there `import warnings` is the standard library.
    known_modules = flat_known_modules(graph, target_pkg, modules)  # R1-C94 D3: + root anchor
    project = _jedi_project(search_path) if deep else None
    # R1-C30-f1: a call to a re-exported name points at a name that is not a definition.
    # The structural pass already recorded where each re-export really leads.
    reexports = _reexport_index(graph)
    nodes = graph.nodes
    for modpath in sorted(modules):
        if only is not None and modpath not in only:
            continue
        mod = modules[modpath]
        fp = module_file(mod)  # None for a namespace dir (R1-C21)
        if fp is None:
            continue
        try:
            source = fp.read_text(encoding="utf-8")
            tree = ast.parse(source)
        except (OSError, SyntaxError):
            continue
        imports = module_imports(mod, modpath, known_modules, tree=tree)  # R1-C21: flat-aware
        # R1-C30: names a function imports in its own body, gated on the same indented-
        # import rule the structural pass uses — an ordinary module costs no extra walk.
        is_pkg = fp.name == "__init__.py" or (
            known_modules.same_name is not None and fp.name == "__init__.pyi")
        local_imports = (_local_import_maps(tree, modpath, is_pkg,
                                            known_modules)
                         if known_modules.same_name or NESTED_IMPORT_HINT.search(source) else {})
        modmembers = set(mod.members.keys())
        script = _jedi_script(source, fp, project) if deep else None
        nested: dict[tuple[str, str], dict] = {}
        # R1-C46: the surviving definition says which earlier bodies it replaced. Stamped
        # here because this pass holds the AST; the walkers below skip those bodies.
        _stamp_shadows(graph, tree, modpath)
        walked_here: set[str] = set()   # R1-C74: nodes that already took a body in this module
        shadow_skip = _shadow_map(tree)[0]
        functions = _named_functions_scoped(tree)
        postponed = any(isinstance(stmt, ast.ImportFrom) and stmt.module == "__future__"
                        and any(alias.name == "annotations" for alias in stmt.names) for stmt in tree.body)
        field_types = _constructor_field_types(functions, modpath, nodes, postponed=postponed)
        literal_getattr = (LiteralGetattr(tree, modpath, nodes)
                           if "getattr" in source and fp.suffix == ".py" else None)
        for fnode, class_stack, scope in functions:
            node_id = _node_id(modpath, class_stack, fnode.name)
            local = local_imports.get(id(fnode))
            fn_imports = {**imports, **local} if local else imports
            # R1-C74: a def nested in a function is never a definition node, whatever its
            # name. `_node_id` sees only the class chain, so `def getfixturedefs` inside a method
            # of `FixtureManager` used to *become* the method `FixtureManager.getfixturedefs` —
            # its calls and edges attributed to a namesake (found by the conservation check).
            nested_in_function = len(scope) > len(class_stack)
            if node_id not in graph.nodes or nested_in_function:
                # R1-C22 D3: a closure / dynamically-built class body is not a definition
                # node, but the calls inside it are real. Attribute them to the innermost
                # definition that *does* exist instead of discarding them.
                owner = _nearest_owner(graph, modpath, scope)
                if owner is not None:
                    _collect_nested_calls(graph, owner, fnode, modpath, fn_imports,
                                          modmembers, script, target_pkg, nested,
                                          known_modules, reexports)
                continue
            members = _class_members(mod, class_stack, modules) if class_stack else {}
            class_prefix = ".".join([modpath, *class_stack]) if class_stack else ""
            instance_fields = field_types.get(tuple(class_stack)) if fnode.name != "__init__" else None
            receiver = _instance_receiver(fnode) if instance_fields else None
            if receiver and receiver in _rebound_names(fnode):
                receiver = None

            def fast(call, _cp=class_prefix, _im=fn_imports, _mm=modmembers, _me=members,
                     _receiver=receiver, _fields=instance_fields):
                return _resolve(call, modpath, _cp, _im, _mm, _me, reexports, nodes,
                                receiver=_receiver, instance_fields=_fields)
            resolve = (_deep_then_fast(graph, script, target_pkg, fast, modpath, known_modules, fn_imports)
                       if script else fast)
            _process_function(graph, node_id, fnode, resolve,
                              accumulate=node_id in walked_here, literal_getattr=literal_getattr)
            walked_here.add(node_id)
            # R1-C22 D1: functions/classes named as *values* here (dispatch tables,
            # `default=` callbacks) — a use the call layer cannot see.
            _emit_name_references(graph, node_id, fnode, modpath, fn_imports, modmembers,
                                  decorators_of=fnode, reexports=reexports)
            if members:
                _emit_self_references(graph, node_id, fnode, members)
        # R1-C22 D2: module-level statements are a scope of their own, never walked
        # above — import-time calls and dispatch tables live here.
        def mod_fast(call, _im=imports, _mm=modmembers):
            return _resolve(call, modpath, "", _im, _mm, {}, reexports, nodes)
        mod_resolve = (_deep_then_fast(graph, script, target_pkg, mod_fast, modpath, known_modules, imports)
                       if script else mod_fast)
        # R1-C120/f1: the module is the scope — a factory returning `import_module(...)` and the functions that
        # `getattr` the module it returns are usually different functions of one runner module.
        _emit_dispatch_references(graph, modpath, list(ast.walk(tree)))
        _process_module_level(graph, modpath, tree, mod_resolve, imports, modmembers,
                              reexports, shadow_skip=shadow_skip)
        # R1-C74: class bodies run at import time and were walked by nobody.
        _process_class_bodies(graph, modpath, tree, mod_resolve, imports, modmembers,
                              script, target_pkg, nested, known_modules, reexports,
                              skip=shadow_skip, local_imports=local_imports, is_pkg=is_pkg)
        _emit_nested_calls(graph, nested)


# -- function-local imports (R1-C30) -----------------------------------------

def _local_import_maps(tree, modpath: str, is_pkg: bool, known_modules) -> dict[int, dict]:
    """``id(function node) -> {bound name: import target}`` for imports written *inside* it.

    R1-C29 taught the **import map** to see a function-local import; call resolution was
    left as it was, so `def go(): from leaf import helper; return helper(x)` produced a
    module→module `imports` edge and still no `calls` edge on the fast tier. Deep (jedi)
    resolved it, which made the asymmetry look like a deep-only capability question when
    it was really a missing map — the same shape as the R1-C29 finding, one layer down.

    **Per function, never merged into the module map.** A name imported inside `go` is
    bound in `go`'s scope and nowhere else; folding these into the module-level map would
    resolve `helper(x)` in a sibling function that never imported it — buying recall with
    exactly the false edges we hold against the tools that walk name-matched call edges.
    Enclosing *function* scopes are inherited, because Python's lexical scoping really does
    make an outer function's import visible in a closure; a **class body** is not, since
    class scope is not visible inside its methods, so imports written there are ignored
    here (they are still eager dependencies, and the import graph records them as such).

    Order within a function is not modelled: an import at the bottom of a body resolves a
    call above it. That is the same approximation the module-level map already makes, and
    it errs toward the resolution the reader expects.
    """
    maps: dict[int, dict] = {}

    def collect(stmt, into: dict) -> None:
        _collect_scope_binding(stmt, modpath, is_pkg, known_modules, into)

    def visit(node, chain: dict | None, direct: dict | None) -> None:
        """``chain`` is what nested functions inherit; ``direct`` is where imports at this
        level land (``None`` at module level — griffe already has those — and in a class
        body, whose bindings no method can see)."""
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                own = dict(chain) if chain else {}
                maps[id(child)] = own
                visit(child, own, own)
            elif isinstance(child, ast.ClassDef):
                visit(child, chain, None)
            elif isinstance(child, (ast.Import, ast.ImportFrom)):
                if direct is not None:
                    collect(child, direct)
            else:
                visit(child, chain, direct)

    visit(tree, None, None)
    return {k: v for k, v in maps.items() if v}


def _collect_scope_binding(stmt, modpath, is_pkg, known_modules, imports, *, layout_only=False):
    layout = getattr(known_modules, "same_name", None)
    for binding in source_bindings(stmt, modpath, "__init__.py" if is_pkg else ""):
        if binding.name == "*":
            continue
        if layout is not None and layout.applies(binding):
            bind_import(imports, binding, layout)
        elif not layout_only:
            imports[binding.head] = qualify_target(binding.griffe_target, modpath, known_modules)


# -- re-exports (R1-C30-f1) --------------------------------------------------

def _reexport_index(graph) -> dict[tuple[str, str], str]:
    """``(module id, exported name) -> the definition it actually names``.

    Built from the `export` edges the structural pass already emits, so this adds no
    parsing and cannot disagree with what the graph says about re-exports.
    """
    index: dict[tuple[str, str], str] = {}
    for e in graph.edges:
        if e.type == "export":
            name = e.extras.get("as")
            if name:
                index[(e.source, name)] = e.target
    return index


def _follow_reexport(target: str, reexports, nodes) -> str:
    """`pkg.registry.helper` -> `pkg.inner.helper` when `registry` only re-exports it.

    A package that re-exports its API (`from .impl import run` in `__init__.py`) is the
    most ordinary shape in Python, and the fast tier resolved a call to it to a *name that
    is not a definition*: `pkg.registry.helper` is no node, so the edge was dropped by the
    soundness guard — silently, and next to a sibling call on the same line that resolved.
    The deep tier followed the alias and got the edge, which is what made this look like a
    type-inference question. It is not: the re-export is already an edge in the graph.

    Followed transitively (a re-export of a re-export is one too) with a visited guard,
    and only while the current target names nothing. If no hop lands on a definition the
    original target is returned unchanged, so an unresolvable call stays unresolved rather
    than being pointed at a plausible neighbour.
    """
    if target in nodes:
        return target
    seen = {target}
    cur = target
    while "." in cur:
        module, _, name = cur.rpartition(".")
        nxt = reexports.get((module, name))
        if nxt is None or nxt in seen:
            return target
        if nxt in nodes:
            return nxt
        seen.add(nxt)
        cur = nxt
    return target


# -- jedi (deep tier) --------------------------------------------------------

def _jedi_project(search_path):
    import jedi
    return jedi.Project(str(search_path)) if search_path else None


def _jedi_script(source, path, project):
    import jedi
    return jedi.Script(code=source, path=str(path), project=project)


def _callee_pos(func):
    """(line, column) of the callee name for jedi.goto (jedi cols are 0-based+1)."""
    if isinstance(func, ast.Name):
        return func.lineno, func.col_offset + 1
    if isinstance(func, ast.Attribute):
        return func.end_lineno, func.end_col_offset  # last char of the attr name
    return None


def _flat_qualify(full_name: str, modpath: str, known_modules) -> str | None:
    """A jedi answer that names a **sibling module** by bare name → its package id.

    The mirror of :func:`codemap.extract.gsource.module_imports` at the jedi boundary
    (R1-C26, issue #10). In a flat layout the directory itself is on ``sys.path``, so
    ``from leaf import helper`` makes jedi report ``leaf.helper`` — a perfectly correct
    answer that every ``startswith(pkg + ".")`` test reads as *external*. The deep tier
    was never taught the flat-layout inference R1-C21 gave the structural and fast layers,
    so on such a target it classified every cross-module call as external and dropped it.

    Same guard as the import-edge rule: only a name that is not already package-internal,
    and only when its head names a module sitting **beside** the caller.
    """
    return flat_resolve(full_name, modpath, known_modules)  # R1-C94: sibling, then root


def _resolve_jedi(call, script, target_pkg, *, modpath="", known_modules=frozenset()):
    """Resolve a call-site to a definition via jedi type inference.

    Returns (target_id, resolution). ``deep`` = internal hit; ``external`` =
    resolved outside the package; ``unresolved`` = jedi found nothing.
    """
    pos = _callee_pos(call.func)
    if pos is None:
        return "", "unresolved"
    try:
        defs = script.goto(pos[0], pos[1], follow_imports=True, follow_builtin_imports=False)
    except Exception:
        return "", "unresolved"
    if not defs:
        return "", "unresolved"
    layout = getattr(known_modules, "same_name", None)
    names = []
    for definition in defs:
        name = definition.full_name
        if name and layout:
            name = layout.jedi_target(name, definition.module_path)
        if name:
            names.append(name)
    names.sort()
    internal = [n for n in names
                if n == target_pkg or n.startswith(target_pkg + ".")]
    if internal:
        return internal[0], "deep"
    # R1-C26: a flat-layout sibling is internal, it just does not look it.
    for n in names:
        qualified = _flat_qualify(n, modpath, known_modules)
        if qualified:
            return qualified, "deep"
    return ("", "external") if names else ("", "unresolved")


# -- griffe context ----------------------------------------------------------

def _index_modules(root) -> dict:
    out: dict = {}

    def walk(o):
        if o.kind.value == "module":
            out[o.canonical_path] = o
        for m in o.members.values():
            if not m.is_alias and m.kind.value in ("module", "class"):
                walk(m)

    walk(root)
    return out


def _class_members(mod, class_stack, modules) -> dict:
    """Map ``member_name -> owning-class canonical id`` for the enclosing class.

    Includes members inherited from internal base classes, each keyed to the base
    class that actually defines it — so ``self.<inherited>()`` resolves to the base
    method's real id, not a phantom ``ThisClass.<inherited>`` that is not a node
    (fast-tier soundness, R1-C13-f1). Own members win over inherited (override).
    """
    obj = mod
    for cname in class_stack:
        obj = obj.members.get(cname)
        if obj is None:
            return {}
    owners = {name: obj.canonical_path for name in obj.members}
    for base in getattr(obj, "bases", None) or []:
        bpath = getattr(base, "canonical_path", None) or ""
        if bpath.startswith(f"{mod.canonical_path.split('.')[0]}."):
            *modparts, cname = bpath.split(".")
            bmod = modules.get(".".join(modparts))
            if bmod and cname in bmod.members:
                bclass = bmod.members[cname]
                try:
                    inherited = list(bclass.members)
                except (griffe.AliasResolutionError, griffe.CyclicAliasError):
                    # R1-C95 / design D3: the base is the package's re-export of a class
                    # from a package nobody loaded. Its members are unknown, so
                    # `self.<inherited>()` stays unresolved, as for a base imported straight
                    # from that package; the build goes on.
                    continue
                for name in inherited:
                    owners.setdefault(name, bclass.canonical_path)  # own already set → keep
    return owners


# -- ast scope walking -------------------------------------------------------

_DEF_NODES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
# Decorators that make a repeated binding of one name legitimate (R1-C46 / D2): an
# `@overload` *before* the implementation, a property accessor or a singledispatch
# registration *after* the first binding. Matched on the decorator's last dotted segment
# with any call stripped, so `typing.overload` and `@f.register(int)` both count.
_EXEMPT_EARLIER = frozenset({"overload"})
_EXEMPT_LATER = frozenset({"setter", "getter", "deleter", "register"})


def _decorator_tails(node) -> list[str]:
    out = []
    for d in node.decorator_list:
        text = ast.unparse(d).split("(", 1)[0]
        out.append(text.rsplit(".", 1)[-1])
    return out


def _rebinding_is_legitimate(earlier, later) -> bool:
    if later.name == "_":
        return True  # singledispatch convention
    if any(t in _EXEMPT_EARLIER for t in _decorator_tails(earlier)):
        return True
    return any(t in _EXEMPT_LATER for t in _decorator_tails(later))


def _shadow_map(tree) -> tuple[set[int], dict, list[tuple[int, int]]]:
    """Definitions that a later definition of the same name in the same body replaces.

    R1-C46: griffe keeps the **last** body of a name defined twice and drops the first
    without a word; the AST walkers here used to visit *both* and attribute both bodies'
    calls to the one surviving node. Every walker skips the replaced subtree,
    and the surviving node records which bindings it replaced. A decorator on
    an earlier definition can retain its object independently of that binding.

    Only a *direct* statement of a module, class or function body shadows or is
    shadowed. A definition under ``if`` / ``try`` / ``with`` is conditional on either
    side (``if TYPE_CHECKING:``, an ``except ImportError`` fallback): it neither replaces
    nor is replaced, and both bodies keep being walked — the honest over-approximation.

    Returns ``(ids of AST nodes to skip, records, replaced line ranges)``; ``records`` maps
    ``(scope chain, name)`` to all replaced ``linenos`` and, when present, a
    ``decorated`` subset. ``node`` marks a class-only scope chain, where the survivor
    has a canonical definition node.
    """
    skip: set[int] = set()
    records: dict[tuple[tuple[str, ...], str], dict] = {}
    ranges: list[tuple[int, int]] = []

    def walk(node, scope: list[str], kinds: list[str]) -> None:
        if isinstance(node, (ast.Module, *_DEF_NODES)):
            last: dict[str, ast.AST] = {}
            for stmt in node.body:
                if not isinstance(stmt, _DEF_NODES):
                    continue
                prev = last.get(stmt.name)
                if prev is not None and not _rebinding_is_legitimate(prev, stmt):
                    skip.add(id(prev))
                    ranges.append((prev.lineno, getattr(prev, "end_lineno", prev.lineno)))
                    rec = records.setdefault((tuple(scope), stmt.name),
                                             {"linenos": [], "node": all(k == "c" for k in kinds)})
                    rec["linenos"].append(prev.lineno)
                    if prev.decorator_list:
                        rec.setdefault("decorated", []).append(prev.lineno)
                last[stmt.name] = stmt
        for child in ast.iter_child_nodes(node):
            if id(child) in skip:
                continue
            if isinstance(child, ast.ClassDef):
                walk(child, scope + [child.name], kinds + ["c"])
            elif isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                walk(child, scope + [child.name], kinds + ["f"])
            else:
                walk(child, scope, kinds)

    walk(tree, [], [])
    return skip, records, ranges


def _stamp_shadows(graph, tree, prefix: str) -> None:
    """Record replaced bindings and any earlier decorated lines on the survivor."""
    for (scope, name), rec in _shadow_map(tree)[1].items():
        if not rec["node"]:
            continue
        nid = ".".join([prefix, *scope, name])
        if nid in graph.nodes:
            extras = graph.nodes[nid].extras
            extras["shadows"] = sorted(rec["linenos"])
            if rec.get("decorated"):
                extras["decorated_shadows"] = sorted(rec["decorated"])


def _named_functions(tree):
    """Yield (FunctionDef, [class names]) for functions reachable as definitions.

    Tracks the class nesting so we can rebuild canonical ids. Functions nested
    inside other functions are still yielded but filtered out by the caller
    (their id won't match a graph node). A definition shadowed by a later one of
    the same name in the same body is not yielded (R1-C46, :func:`_shadow_map`).
    """
    results = []
    skip = _shadow_map(tree)[0]

    def visit(node, class_stack):
        for child in ast.iter_child_nodes(node):
            if id(child) in skip:
                continue
            if isinstance(child, ast.ClassDef):
                visit(child, class_stack + [child.name])
            elif isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                results.append((child, list(class_stack)))
                visit(child, class_stack)  # descend for nested classes/defs
            else:
                visit(child, class_stack)

    visit(tree, [])
    return results


def _node_id(modpath: str, class_stack: list[str], funcname: str) -> str:
    return ".".join([modpath, *class_stack, funcname])


def _own_calls(fnode):
    """Call nodes in a function's own body — not inside nested defs/classes."""
    return [n for n in _own_nodes(fnode) if isinstance(n, ast.Call)]


def _own_nodes(fnode):
    """Every AST node in a function's own body — not descending into nested defs/classes.

    Same scope boundary as ``_own_calls``: a nested/closure ``def`` (or a class body)
    is its own definition node with its own metrics, so we stop at it to avoid
    double-counting its complexity in the enclosing function.
    """
    def visit(node):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                continue  # belongs to the nested scope
            yield child
            yield from visit(child)

    yield from visit(fnode)


# -- per-function resolution + control ---------------------------------------

def _deep_then_fast(graph, script, target_pkg, fast, modpath, known_modules, imports):
    """Deep tier = jedi **union** the name resolver, not jedi instead of it (R1-C26).

    The two tiers used to be exclusive: with ``deep=True`` every call went to jedi and the
    name-based resolver was never consulted, so anything jedi could not see was lost even
    when the cheap tier had it. That made ``--deep`` a *downgrade* on a flat layout — jedi
    cannot follow ``from leaf import helper`` when ``leaf`` is a sibling on ``sys.path``, so
    the reporter's target went from 158 cross-module call edges on fast to **0** on deep
    (issue #10). It also cost a handful of true edges on ordinary packaged targets.

    Fallback only on ``unresolved`` — jedi finding *nothing*. When jedi answers
    ``external`` it resolved the name to a definition outside the package, and that answer
    is better than a name-based guess that might match an internal symbol by coincidence.
    """
    def resolve(call):
        if getattr(known_modules, "same_name", None) is not None:
            _, target, _ = _call_import(call.func, imports)
            if isinstance(target, LayoutBinding):
                return fast(call)
        target, resolution = _resolve_jedi(call, script, target_pkg,
                                           modpath=modpath, known_modules=known_modules)
        # Fall back when jedi produced nothing emittable: no answer at all, or an internal
        # name that is not a graph node (a local it typed to its own scope-path, or a
        # `self.x` it bound to the subclass while the method lives on the base). Both used
        # to be discarded by the soundness downgrade in `_process_function`, *after* the
        # cheaper resolver was already out of reach.
        if resolution == "unresolved" or (resolution == "deep"
                                          and target not in graph.nodes):
            return fast(call)
        return target, resolution
    return resolve


def _new_counts() -> dict:
    return {"out": 0, "resolved": 0, "external": 0, "unresolved": 0, "dynamic": 0}


def _tally(counts: dict, graph, target, resolution) -> bool:
    """Count one call site by how it resolved; True when it becomes an internal edge.

    One rule for every scope (R1-C74): a function body, a nested function, module-level
    code and a class body are classified the same way, so their counters can be summed
    and checked against the source.
    """
    counts["out"] += 1
    if resolution in BEHAVIOR_CALL_RES and target and target in graph.nodes:
        counts["resolved"] += 1
        return True
    if resolution == "external":
        counts["external"] += 1
    elif resolution == "dynamic":
        counts["dynamic"] += 1
    else:
        counts["unresolved"] += 1
    return False


def _process_function(graph, node_id, fnode, resolve, accumulate: bool = False,
                      *, literal_getattr=None) -> None:
    """``accumulate``: this node already took a body in this pass (R1-C74). A name defined in
    both branches of an ``if``/``try``, or a legitimate rebinding (a property's setter), keeps
    *both* bodies walked (R1-C46) — their counts add up instead of the last overwriting."""
    counts = _new_counts()
    # F7: edges are deduped caller->callee, so aggregate the per-call-site argument
    # contract before emitting — a refactorer needs "how is it called", and the
    # collapse itself (2 sites -> 1 edge) must stay visible via `callsites`.
    by_target: dict[str, dict] = {}
    calls = _own_calls(fnode)
    literal_targets = literal_getattr.targets(fnode, calls) if literal_getattr else {}
    for call in calls:
        if call in literal_targets:
            target, resolution = literal_targets[call], "literal-getattr"
        else:
            target, resolution = resolve(call)
        # Soundness (R1-C13-f1/f2): an internal call edge must point at a real
        # graph node. A resolver can name a non-node — a local variable jedi typed
        # to its own scope-path, or a nested/closure function that is not a
        # definition node — so downgrade any such target to unresolved rather than
        # emit an edge to nothing (which would poison callers/callees/impact).
        if _tally(counts, graph, target, resolution):
            agg = by_target.setdefault(target, {"resolution": resolution, "shapes": []})
            if ((agg["resolution"] == "annotated-field" and resolution != "literal-getattr")
                    or (agg["resolution"] == "literal-getattr"
                        and RESOLUTIONS["calls", resolution]["confidence"] == "exact")):
                agg["resolution"] = resolution  # retain a stronger route to the same target
            agg["shapes"].append(_arg_shape(call))

    for target in sorted(by_target):
        agg = by_target[target]
        extras = {"resolution": agg["resolution"], **_arg_contract(agg["shapes"])}
        graph.add_edge(Edge("calls", node_id, target, extras=extras))

    node = graph.nodes[node_id]
    if accumulate and "calls" in node.extras:
        for k, v in counts.items():
            node.extras["calls"][k] = node.extras["calls"].get(k, 0) + v
    else:
        node.extras["calls"] = counts
    node.extras["control"] = _control(fnode)
    node.extras["complexity"] = _complexity(fnode)


def _arg_shape(call) -> tuple:
    """(positional_count | None, sorted kwnames, splat?) for one call-site.

    ``None`` positional count / ``splat=True`` mean ``*args``/``**kwargs`` made the
    arity partly unknown — an honest signal for change-set reasoning.
    """
    splat = any(isinstance(a, ast.Starred) for a in call.args) \
        or any(kw.arg is None for kw in call.keywords)
    posargs = None if any(isinstance(a, ast.Starred) for a in call.args) else \
        sum(1 for a in call.args if not isinstance(a, ast.Starred))
    kwnames = sorted(kw.arg for kw in call.keywords if kw.arg is not None)
    return posargs, tuple(kwnames), splat


def _arg_contract(shapes: list[tuple]) -> dict:
    """Aggregate call-site shapes into an edge argument contract (F7)."""
    posargs = sorted({s[0] for s in shapes if s[0] is not None})
    kwnames = sorted({k for s in shapes for k in s[1]})
    splat = any(s[2] for s in shapes)
    contract: dict = {"callsites": len(shapes)}
    if posargs:
        contract["posargs"] = posargs
    if kwnames:
        contract["kwargs"] = kwnames
    if splat:
        contract["splat"] = True
    return contract


def _is_internal(target: str, modpath: str) -> bool:
    """R1-C71/D3: the package root is inside the package. ``startswith(pkg + ".")`` alone
    filed ``import pkg; pkg.f()`` — and the bound name of ``import pkg.a.b`` — as external."""
    root = modpath.split(".")[0]
    return target == root or target.startswith(root + ".")


def _attr_chain(node) -> tuple[str, list[str]] | None:
    """``a.b.c`` → ``("a", ["b", "c"])`` when the chain bottoms out in a plain name."""
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if not isinstance(node, ast.Name):
        return None
    return node.id, parts[::-1]


def _instance_receiver(fnode) -> str | None:
    positional = fnode.args.posonlyargs + fnode.args.args
    if positional and not {"staticmethod", "classmethod"}.intersection(_decorator_tails(fnode)):
        return positional[0].arg
    return None


def _rebound_names(fnode) -> set[str]:
    bound = _local_bindings(fnode, include_parameters=False)
    for node in _own_nodes(fnode):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            bound.update(alias.asname or alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, (ast.MatchAs, ast.MatchStar)) and node.name:
            bound.add(node.name)
        elif isinstance(node, ast.MatchMapping) and node.rest:
            bound.add(node.rest)
        elif isinstance(node, ast.Lambda):
            args = node.args
            bound.update(a.arg for a in [*args.posonlyargs, *args.args, *args.kwonlyargs,
                                         args.vararg, args.kwarg] if a is not None)
    return bound


def _is_field(node, receiver: str) -> bool:
    return isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == receiver


def _constructor_field_types(functions, modpath, nodes, *, postponed: bool) -> dict[tuple[str, ...], dict[str, str]]:
    """Trust one visible store of an unchanged, simply annotated constructor parameter."""
    methods = {}
    for fn, classes, scope in functions:
        if classes and classes == scope:
            methods.setdefault(tuple(classes), []).append(fn)
    result = {}
    for classes, functions_in_class in methods.items():
        ctors = [fn for fn in functions_in_class if fn.name == "__init__"]
        if len(ctors) != 1 or not isinstance(ctors[0], ast.FunctionDef):
            continue
        ctor = ctors[0]
        receiver = _instance_receiver(ctor)
        if not receiver:
            continue
        params = {}
        for arg in ctor.args.posonlyargs + ctor.args.args + ctor.args.kwonlyargs:
            annotation = arg.annotation
            name = annotation.id if isinstance(annotation, ast.Name) else (
                annotation.value if isinstance(annotation, ast.Constant) else None)
            if arg.arg != receiver and isinstance(name, str) and name.isidentifier():
                target = f"{modpath}.{name}"
                node = nodes.get(target)
                deferred = postponed or isinstance(annotation, ast.Constant)
                if (node and node.kind == "class"
                        and (deferred or (node.lineno is not None and node.lineno < ctor.lineno))):
                    params[arg.arg] = target
        if not params:
            continue
        rebound = _rebound_names(ctor)
        if receiver in rebound:
            continue
        candidates = {}
        for stmt in ctor.body:
            if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1:
                target = stmt.targets[0]
            elif isinstance(stmt, ast.AnnAssign):
                target = stmt.target
            else:
                continue
            value = stmt.value
            if (_is_field(target, receiver) and isinstance(value, ast.Name)
                    and value.id in params and value.id not in rebound):
                candidates[target.attr] = params[value.id]
        if not candidates:
            continue
        writes = dict.fromkeys(candidates, 0)
        for method in functions_in_class:
            bound = _instance_receiver(method)
            if not bound:
                continue
            for node in _own_nodes(method):
                if _is_field(node, bound) and isinstance(node.ctx, (ast.Store, ast.Del)):
                    if node.attr in writes:
                        writes[node.attr] += 1
                elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                      and node.func.id in ("setattr", "delattr") and len(node.args) >= 2
                      and isinstance(node.args[0], ast.Name) and node.args[0].id == bound):
                    name = node.args[1]
                    if isinstance(name, ast.Constant) and isinstance(name.value, str):
                        if name.value in writes:
                            writes[name.value] += 1
                    else:
                        for field in writes:
                            writes[field] += 1
        verified = {name: cls for name, cls in candidates.items() if writes[name] == 1}
        if verified:
            result[classes] = verified
    return result


def _call_import(expr, imports):
    """Match the longest imported prefix of a direct name or attribute chain."""
    chain = _attr_chain(expr)
    if chain is not None:
        head, parts = chain
        for size in range(len(parts), -1, -1):
            bound = ".".join([head, *parts[:size]]) if size else head
            if bound in imports:
                return bound, imports[bound], parts[size:]
    return None, None, ()



def _resolve(call, modpath, class_prefix, imports, modmembers, members, reexports=None,
             nodes=frozenset(), *, receiver=None, instance_fields=None):
    """Return the target and the route used to resolve an explicit call."""
    f = call.func
    if isinstance(f, ast.Name):
        name = f.id
        if name in imports:
            tgt = imports[name]
            if not tgt:
                return "", "unresolved"
            if _is_internal(tgt, modpath):
                return _follow_reexport(tgt, reexports or {}, nodes), "imported"
            return tgt, "external"
        if name in modmembers:
            return f"{modpath}.{name}", "module"
        if name in _BUILTINS:
            return name, "external"
        return name, "unresolved"
    if isinstance(f, ast.Attribute):
        attr = f.attr
        recv = f.value
        if isinstance(recv, ast.Name):
            if recv.id in _SKIP_RECEIVERS and attr in members and class_prefix:
                # method call on self — resolve to the class that actually defines
                # the member (own or a base), never a phantom same-class id.
                return f"{members[attr]}.{attr}", "self"
            if recv.id in modmembers and recv.id not in imports:
                return f"{modpath}.{recv.id}.{attr}", "module"
        # R1-C71 (design ``attribute_chain_calls.md``): a callee rooted at an imported name,
        # at any depth. Internal: follow it hop by hop, each hop through a re-export when the
        # name is no node (D1) — the depth-1 case is the one-hop instance and answers as it
        # always did; the soundness guard downstream still refuses a target that is no node,
        # so `b.registry.get()` stays unresolved. External: external at any depth (D2) —
        # `np.random.rand()` is no more unknown than `np.zeros()`.
        chain = _attr_chain(f)
        if (receiver is not None and chain is not None and chain[0] == receiver
                and len(chain[1]) == 2):
            owner = instance_fields.get(chain[1][0])
            target = f"{owner}.{attr}" if owner else None
            if target in nodes and nodes[target].kind == "function":
                return target, "annotated-field"
        bound, tgt, parts = _call_import(f, imports)
        if bound is not None:
            if not tgt:
                return "", "unresolved"
            if not _is_internal(tgt, modpath):
                return f"{tgt}.{'.'.join(parts)}", "external"
            # R1-C75 (design ``reexported_class_calls.md``): the head first. A class bound through
            # a package re-export (`from pkg import Cls`) is no node under the package's name, so
            # `Cls.method()` died on its first hop while `Cls()` resolved. Unchanged for a head that
            # is a node or names no re-export.
            cur = _follow_reexport(tgt, reexports or {}, nodes)
            for part in parts:
                cur = _follow_reexport(f"{cur}.{part}", reexports or {}, nodes)
            if len(parts) == 1 or cur in nodes:
                return cur, "imported"
            # a deeper chain that lands on no definition (`b.registry.get("k")`) keeps the
            # answer it had before R1-C71: string-keyed dispatch, else unresolved
        # X.method('literal', ...) — dynamic string-keyed dispatch (registry/dict)
        if call.args and isinstance(call.args[0], ast.Constant) \
                and isinstance(call.args[0].value, str) and attr in ("create", "get", "register"):
            return "", "dynamic"
        return "", "unresolved"
    return "", "unresolved"


def _control(fnode) -> dict:
    """Coarse control-flow skeleton of a function body (structure, not meaning)."""
    branches = loops = 0
    has_try = has_yield = False
    for node in ast.walk(fnode):
        if isinstance(node, ast.If):
            branches += 1
        elif isinstance(node, (ast.For, ast.AsyncFor, ast.While)):
            loops += 1
        elif isinstance(node, ast.Try):
            has_try = True
        elif isinstance(node, (ast.Yield, ast.YieldFrom)):
            has_yield = True
    out = {"branches": branches, "loops": loops}
    if has_try:
        out["try"] = True
    if has_yield:
        out["generator"] = True
    if isinstance(fnode, ast.AsyncFunctionDef):
        out["async"] = True
    return out


# -- complexity metrics (R1-C4) ----------------------------------------------
#
# Source-only, deterministic, stdlib-only — computed in the same AST pass as the
# control skeleton, over the function's *own* body (nested defs are separate nodes
# with their own metrics). All numbers are intrinsic to the code, so they live on
# the node in extras and need no source at query time. codemap's value here is not
# the metrics themselves (radon has those) but combining them with the graph's
# structural signals (coupling, fan-in/out) — see Query.hotspots.

def _cyclomatic(fnode) -> int:
    """McCabe cyclomatic complexity = 1 + number of decision points.

    Decision points (radon-compatible): ``if``/``elif`` (each ``elif`` is a nested
    ``If``), ternary ``IfExp``, ``for``/``while``, each ``except`` handler, each
    boolean operand join (``a and b and c`` → +2), each comprehension clause and its
    filters, and each ``match`` case.
    """
    cc = 1
    for node in _own_nodes(fnode):
        if isinstance(node, (ast.If, ast.IfExp, ast.For, ast.AsyncFor, ast.While,
                             ast.ExceptHandler)):
            cc += 1
        elif isinstance(node, ast.BoolOp):
            cc += len(node.values) - 1
        elif isinstance(node, ast.comprehension):
            cc += 1 + len(node.ifs)
        elif isinstance(node, ast.match_case):
            cc += 1
    return cc


def _halstead_volume(fnode) -> float:
    """Halstead volume ``N * log2(η)`` over operator-symbol nodes + names/constants.

    η = distinct operators + distinct operands; N = their total counts. A body with
    no operators/operands (e.g. ``return``-only) has volume 0.
    """
    op_kinds: set[str] = set()
    operands: set[str] = set()
    n_ops = n_operands = 0
    for node in _own_nodes(fnode):
        if isinstance(node, _OPERATOR_NODES):
            op_kinds.add(type(node).__name__)
            n_ops += 1
        elif isinstance(node, ast.Name):
            operands.add(node.id)
            n_operands += 1
        elif isinstance(node, ast.Constant):
            operands.add(f"{type(node.value).__name__}:{node.value!r}")
            n_operands += 1
    vocab = len(op_kinds) + len(operands)
    length = n_ops + n_operands
    if vocab == 0 or length == 0:
        return 0.0
    return round(length * math.log2(vocab), 2)


def _maintainability(cc: int, volume: float, sloc: int) -> float:
    """Maintainability Index, radon-normalized to 0–100 (higher = more maintainable).

    ``171 − 5.2·ln(V) − 0.23·CC − 16.2·ln(SLOC)`` rescaled to [0, 100]. The comment
    term is omitted (we score per symbol, not per file). ``ln`` inputs are floored at
    1 so a trivial one-liner scores ~100 instead of blowing up.
    """
    ln_v = math.log(volume) if volume > 1 else 0.0
    ln_sloc = math.log(sloc) if sloc > 1 else 0.0
    raw = 171.0 - 5.2 * ln_v - 0.23 * cc - 16.2 * ln_sloc
    return round(max(0.0, raw * 100.0 / 171.0), 1)


def _complexity(fnode) -> dict:
    """Per-function complexity: cyclomatic, Halstead volume, MI, and physical SLOC."""
    cc = _cyclomatic(fnode)
    volume = _halstead_volume(fnode)
    end = getattr(fnode, "end_lineno", None)
    start = getattr(fnode, "lineno", None)
    sloc = (end - start + 1) if (end and start) else 1
    return {"cc": cc, "volume": volume, "sloc": sloc,
            "mi": _maintainability(cc, volume, sloc)}


def _own_name_loads(scope, *, decorators_of=None):
    """Bare ``Name`` loads in a scope's own body that **use a symbol**, not call it.

    Yields ``(node, kind)`` where kind is ``"name"`` (the value form — a dict entry, a
    list element, a ``default=`` callback, an assignment RHS) or ``"annotation"`` (the
    symbol names a *type*). Both are real references and both were missing from the graph,
    but they mean different things — a dispatch table implies runtime liveness, an
    annotation implies a contract — so R1-C22 labels them apart rather than blurring them.

    Excludes the callee position (that is a `calls` edge) and the scope's own decorator
    list (that is `decorated_by`).
    """
    nodes = list(_own_nodes(scope)) if not isinstance(scope, ast.Module) \
        else list(_module_level_nodes(scope))
    skip = {id(n.func) for n in nodes if isinstance(n, ast.Call)}
    for deco in (decorators_of.decorator_list if decorators_of is not None else []):
        skip |= {id(n) for n in ast.walk(deco)}
    annotated: set[int] = set()
    for n in nodes + ([decorators_of] if decorators_of is not None else []):
        for ann in _annotation_nodes(n):
            annotated |= {id(x) for x in ast.walk(ann)}
    found = [(n, "annotation" if id(n) in annotated else "name")
             for n in nodes
             if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load) and id(n) not in skip]
    # R1-C23/D4: a *quoted* annotation was invisible. R1-C22 taught the graph that an
    # annotation is a reference and it only learned the unquoted form — while the quoted
    # one is the standard idiom for a type that would otherwise be a circular import, so
    # the dependencies most worth seeing were exactly the ones dropped.
    for n in nodes + ([decorators_of] if decorators_of is not None else []):
        for ann in _annotation_nodes(n):
            for const in ast.walk(ann):
                if isinstance(const, ast.Constant) and isinstance(const.value, str):
                    found += [(nm, "annotation")
                              for nm in _string_annotation_names(const.value)]
    return found


def _string_annotation_names(text: str) -> list[ast.Name]:
    """Name loads inside a string annotation (``-> "Base"``, ``Optional["Node"]``).

    Parsed, not pattern-matched, so ``"dict[str, Node]"`` yields ``Node`` and a string
    that is not a type expression yields nothing. An unparseable annotation is a type
    checker's problem, not a graph edge — it is skipped in silence.
    """
    try:
        tree = ast.parse(text, mode="eval")
    except (SyntaxError, ValueError):
        return []
    return [n for n in ast.walk(tree)
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)]


def _local_bindings(scope, *, include_parameters: bool = True) -> set[str]:
    """Names bound in a **function** scope, which therefore never mean the module symbol.

    Python binds per scope, not per statement: once a name is assigned anywhere in a
    function, every read of it in that function is the local — so a local that happens to
    share a name with a module-level function is not a reference to it (R1-C22-f1, issue
    #9, the mirror of the under-attribution #7 fixed).

    Covers assignment / augmented / walrus / `for` / `with ... as` / `except ... as`
    (all of which produce a `Name` store or an explicit name), parameters, and nested
    `def`/`class` names. ``global``/``nonlocal`` opt a name back out: it really is the
    module binding then.

    A **function-local import** is deliberately *not* treated as shadowing. It binds the
    name to the symbol it imports, which is the very thing the edge records — suppressing
    it would drop a real reference (measured: it dropped
    ``register_builtin_indicators → IndicatorFactory`` on bquant, where the function
    imports that class inside its own body). The residual case — a local import that
    aliases a *different* symbol sharing a name with a module member — resolves to the
    module member instead; rarer than the identity case, and the same class of
    over-attribution this function otherwise fixes.

    The **module** scope is deliberately not filtered by the caller: rebinding a name at
    module level (`_panel = wrap(_panel)`) does not create a different symbol — it is the
    same node the graph already has.
    """
    bound: set[str] = set()
    declared_global: set[str] = set()

    args = getattr(scope, "args", None)
    if args is not None and include_parameters:
        for a in [*args.posonlyargs, *args.args, *args.kwonlyargs, args.vararg, args.kwarg]:
            if a is not None:
                bound.add(a.arg)
    # names a nested def/class binds in *this* scope (their bodies are separate scopes)
    for child in ast.iter_child_nodes(scope):
        if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            bound.add(child.name)

    for node in _own_nodes(scope):
        if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
            bound.add(node.id)
        elif isinstance(node, ast.ExceptHandler) and node.name:
            bound.add(node.name)
        elif isinstance(node, (ast.Global, ast.Nonlocal)):
            declared_global.update(node.names)
    return bound - declared_global


def _annotation_nodes(node):
    """The annotation sub-trees hanging off one AST node (params, return, AnnAssign)."""
    if isinstance(node, ast.AnnAssign) and node.annotation is not None:
        yield node.annotation
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        if node.returns is not None:
            yield node.returns
        args = node.args
        for a in [*args.posonlyargs, *args.args, *args.kwonlyargs,
                  args.vararg, args.kwarg]:
            if a is not None and a.annotation is not None:
                yield a.annotation


def _module_level_nodes(tree):
    """Every node in module-level code — not descending into any def/class body.

    `add_behavior` walks named functions, so import-time statements were never visited:
    `_register_all_indicators()` at the bottom of a module produced no edge, and the whole
    class of import-time behaviour (registration, availability probes, singletons) was
    invisible to the call graph (R1-C22).
    """
    def visit(node):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                continue  # its own definition node — walked separately
            yield child
            yield from visit(child)

    yield from visit(tree)


def _resolve_name(name, modpath, imports, modmembers, reexports=None, nodes=frozenset()):
    """(target_id, resolution) for a bare name used as a value — the `_resolve` rules for
    ``ast.Name`` minus the call. Only module/imported become edges."""
    if name in imports:
        tgt = imports[name]
        if not tgt:
            return None, "unresolved"
        if _is_internal(tgt, modpath):
            return _follow_reexport(tgt, reexports or {}, nodes), "imported"
        return tgt, "external"
    if name in modmembers:
        return f"{modpath}.{name}", "module"
    return None, "unresolved"


def _emit_name_references(graph, src_id, scope, modpath, imports, modmembers,
                          *, decorators_of=None, reexports=None) -> None:
    """`references` edges for functions/classes named as values (R1-C22 D1).

    No new edge type: `references` is already "dispatch site → the symbol it names".
    Labelled ``resolution="name"`` so an intra-core name-load stays distinguishable from
    the consumer/doc references, and deduped per target with a site count.
    """
    # R1-C22-f1: a load of a locally-bound name is the local, not the module symbol.
    local = set() if isinstance(scope, ast.Module) else _local_bindings(scope)
    counts: dict[tuple[str, str], int] = {}
    for node, kind in _own_name_loads(scope, decorators_of=decorators_of):
        if node.id in local:
            continue
        target, resolution = _resolve_name(node.id, modpath, imports, modmembers,
                                           reexports, graph.nodes)
        if resolution not in ("module", "imported") or not target:
            continue
        tgt_node = graph.nodes.get(target)
        if tgt_node is None or tgt_node.kind not in ("function", "class"):
            continue  # a value, not a callable definition — nothing to reference
        if target == src_id:
            continue  # self-reference (recursion by name) says nothing about liveness
        counts[(target, kind)] = counts.get((target, kind), 0) + 1
    for target, kind in sorted(counts):
        graph.add_edge(Edge("references", src_id, target,
                            extras={"resolution": kind, "sites": counts[(target, kind)]}))


def _emit_self_references(graph, src_id, fnode, members) -> None:
    """`references` edges for a bound method named as a value: ``bus.on("x", self._handler)``,
    ``run(prepare=self._migrate)`` (R1-C118).

    The call position is a `calls` edge already; here only a load of ``self.m``/``cls.m`` that is
    not called — a callback handed on. It was no edge at all, so the method read as "no inbound
    calls, references, or decorators", the strongest dead grade, on the commonest way to register
    a handler. Resolved like a self-call: to the class that defines the member, own or base.
    """
    skip = {id(n.func) for n in _own_nodes(fnode) if isinstance(n, ast.Call)}
    counts: dict[str, int] = {}
    for n in _own_nodes(fnode):
        if (isinstance(n, ast.Attribute) and isinstance(n.ctx, ast.Load) and id(n) not in skip
                and isinstance(n.value, ast.Name) and n.value.id in ("self", "cls")
                and n.attr in members):
            target = f"{members[n.attr]}.{n.attr}"
            tgt = graph.nodes.get(target)
            if tgt is None or tgt.kind != "function" or target == src_id:
                continue
            counts[target] = counts.get(target, 0) + 1
    for target in sorted(counts):
        graph.add_edge(Edge("references", src_id, target,
                            extras={"resolution": "self", "sites": counts[target]}))


def _import_prefix(call) -> str | None:
    """``"pkg.sub."`` from ``import_module(f"pkg.sub.{x}")`` / ``import_module("pkg.sub." + x)``, else None."""
    f = call.func
    name = f.attr if isinstance(f, ast.Attribute) else f.id if isinstance(f, ast.Name) else None
    if name != "import_module" or not call.args:
        return None
    arg = call.args[0]
    head = None
    if isinstance(arg, ast.JoinedStr) and arg.values and isinstance(arg.values[0], ast.Constant):
        head = arg.values[0].value
    elif (isinstance(arg, ast.BinOp) and isinstance(arg.op, ast.Add) and isinstance(arg.left, ast.Constant)):
        head = arg.left.value
    if not isinstance(head, str) or not head.endswith("."):
        return None   # not a package prefix: nothing to claim about
    return head


def _emit_dispatch_references(graph, src_id, nodes) -> None:
    """`references` edges for dispatch by name (R1-C120): a module that imports ``pkg.sub.<name>`` from a
    string with a literal prefix and reads ``getattr(<x>, "run")`` reaches every ``pkg.sub.<mod>.run``.

    The scope is the whole module, sourced from the module node (R1-C120/f1): in the consumer's runner the
    factory (`module_for` → `import_module(...)`) and the readers (`getattr(module, "run")`, `"empty"`) are three
    different functions, and pairing within one function claimed nothing there.

    The commonest plugin shape — a runner that loads a module by name and calls its ``run`` — made no edge, so
    each plugin's ``run`` read as uncalled public code, graded high. Claimed only with both halves in one scope:
    a literal package prefix (ending in a dot) and a literal attribute name. Every module directly under the
    prefix is taken as reachable; that is what the runner can load.
    """
    prefixes = {pre for n in nodes if isinstance(n, ast.Call) for pre in [_import_prefix(n)] if pre}
    if not prefixes:
        return
    attrs = {n.args[1].value for n in nodes
             if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in ("getattr", "hasattr")
             and len(n.args) >= 2 and isinstance(n.args[1], ast.Constant) and isinstance(n.args[1].value, str)}
    if not attrs:
        return
    for pre in sorted(prefixes):
        for nid, node in graph.nodes.items():
            if node.kind != "function" or not nid.startswith(pre) or nid == src_id:
                continue
            mod, _, attr = nid[len(pre):].rpartition(".")
            if attr in attrs and mod and "." not in mod:
                graph.add_edge(Edge("references", src_id, nid, extras={"resolution": "dispatch"}))


def _process_module_level(graph, modpath, tree, resolve, imports, modmembers,
                          reexports=None, shadow_skip=None) -> None:
    """Calls and value-references in module-level code, sourced from the module (D1/D2).

    R1-C74: the module node also carries ``extras.calls`` — its sites used to make edges
    and appear in no resolution figure.
    """
    by_target: dict[str, dict] = {}
    counts = _new_counts()
    for call in (n for n in _module_level_nodes(tree) if isinstance(n, ast.Call)):
        target, resolution = resolve(call)
        if _tally(counts, graph, target, resolution):
            agg = by_target.setdefault(target, {"resolution": resolution, "shapes": []})
            agg["shapes"].append(_arg_shape(call))
    if modpath in graph.nodes:
        graph.nodes[modpath].extras["calls"] = counts
        # R1-C74 D1: a replaced body is not walked (R1-C46) — said, not absorbed.
        skipped = _shadow_map(tree)[0] if shadow_skip is None else shadow_skip
        if skipped:
            seen: set[int] = set()
            for node in ast.walk(tree):
                if id(node) in skipped:
                    seen.update(id(c) for c in ast.walk(node) if isinstance(c, ast.Call))
            if seen:
                graph.nodes[modpath].extras["calls_shadowed"] = len(seen)
    for target in sorted(by_target):
        agg = by_target[target]
        graph.add_edge(Edge("calls", modpath, target,
                            extras={"resolution": agg["resolution"],
                                    **_arg_contract(agg["shapes"])}))
    _emit_name_references(graph, modpath, tree, modpath, imports, modmembers,
                          reexports=reexports)


def _process_class_bodies(graph, modpath, tree, resolve, imports, modmembers, script,
                          target_pkg, nested, known_modules=frozenset(), reexports=None,
                          skip=None, local_imports=None, is_pkg=False) -> None:
    """Calls in class bodies outside their methods — bases, keywords, decorators, statements.

    R1-C74 (design ``call_site_conservation.md`` D1). A class body runs at import time, so a
    class that is a graph node is the source of its own ``calls`` edges and carries
    ``extras.calls``, resolved like module-level code. A class nested in a function runs
    when the function does: its sites go to the owner as nested, like a closure's. Shadowed
    definitions are skipped, as everywhere (R1-C46).
    """
    skip = _shadow_map(tree)[0] if skip is None else skip

    def visit(node, scope, in_function, lexical_imports):
        for child in ast.iter_child_nodes(node):
            if id(child) in skip:
                continue
            if isinstance(child, ast.ClassDef):
                cscope = scope + [child.name]
                calls = [n for n in _own_nodes(child) if isinstance(n, ast.Call)]
                cid = ".".join([modpath, *cscope])
                class_resolve = None
                if getattr(known_modules, "same_name", None) is not None:
                    class_imports = lexical_imports.copy()
                    body = ast.Module(body=child.body, type_ignores=[])
                    for stmt in scope_imports(body):
                        _collect_scope_binding(stmt, modpath, is_pkg, known_modules,
                                               class_imports, layout_only=True)
                    body_calls = {id(call) for call in _own_calls(body)}

                    def class_fast(call):
                        bindings = class_imports if id(call) in body_calls else lexical_imports
                        return _resolve(call, modpath, "", bindings, modmembers, {},
                                        reexports, graph.nodes)

                    def class_resolve(call):
                        if id(call) in body_calls:
                            return body_resolve(call)
                        return header_resolve(call)

                    body_resolve = header_resolve = class_fast
                    if script:
                        body_resolve = _deep_then_fast(graph, script, target_pkg, class_fast,
                                                       modpath, known_modules, class_imports)
                        header_resolve = _deep_then_fast(graph, script, target_pkg, class_fast,
                                                         modpath, known_modules, lexical_imports)
                if not in_function and cid in graph.nodes:
                    counts = _new_counts()
                    by_target: dict[str, dict] = {}
                    for call in calls:
                        target, resolution = (class_resolve or resolve)(call)
                        if _tally(counts, graph, target, resolution) and target != cid:
                            agg = by_target.setdefault(target, {"resolution": resolution,
                                                                "shapes": []})
                            agg["shapes"].append(_arg_shape(call))
                    graph.nodes[cid].extras["calls"] = counts
                    for target in sorted(by_target):
                        agg = by_target[target]
                        graph.add_edge(Edge("calls", cid, target,
                                            extras={"resolution": agg["resolution"],
                                                    **_arg_contract(agg["shapes"])}))
                elif calls:
                    owner = _nearest_owner(graph, modpath, scope)
                    if owner is not None:
                        _collect_nested_calls(graph, owner, child, modpath, lexical_imports, modmembers,
                                              script, target_pkg, nested, known_modules,
                                              reexports, calls=calls, resolve=class_resolve)
                visit(child, cscope, in_function, lexical_imports)
            elif isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                fn_imports = (local_imports or {}).get(id(child))
                visit(child, scope + [child.name], True,
                      {**imports, **fn_imports} if fn_imports else lexical_imports)
            else:
                visit(child, scope, in_function, lexical_imports)

    visit(tree, [], False, imports)


def _named_functions_scoped(tree):
    """Like :func:`_named_functions`, plus the **full** enclosing scope names.

    ``_named_functions`` tracks only class nesting, which is all a definition id needs.
    R1-C22 D3 also has to answer "which definition *contains* this code" for a function
    that is not a definition node itself (a closure, or a method of a dynamically-built
    class), so the whole def/class chain is carried here. Kept as a separate generator
    because `dataflow`/`dispatch`/`attrflow` unpack the two-tuple.
    """
    results = []
    skip = _shadow_map(tree)[0]  # R1-C46: a shadowed body is not walked

    def visit(node, class_stack, scope):
        for child in ast.iter_child_nodes(node):
            if id(child) in skip:
                continue
            if isinstance(child, ast.ClassDef):
                visit(child, class_stack + [child.name], scope + [child.name])
            elif isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                results.append((child, list(class_stack), list(scope)))
                visit(child, class_stack, scope + [child.name])
            else:
                visit(child, class_stack, scope)

    visit(tree, [], [])
    return results


def _nearest_owner(graph, modpath, scope) -> str | None:
    """The innermost enclosing definition of ``scope`` that is a real graph node.

    A call inside a closure is a real call; only the *node it is attributed to* is an
    approximation, so the edge carries ``extras.via="nested"`` (R1-C13 discipline).
    """
    for cut in range(len(scope), 0, -1):
        candidate = ".".join([modpath, *scope[:cut]])
        if candidate in graph.nodes:
            return candidate
    return modpath if modpath in graph.nodes else None


def _collect_nested_calls(graph, owner, fnode, modpath, imports, modmembers,
                          script, target_pkg, out, known_modules=frozenset(),
                          reexports=None, calls=None, resolve=None) -> None:
    """Resolve a non-node function's own calls and stage them under ``owner`` (D3).

    ``fnode`` may also be a class nested in a function (R1-C74): its body runs inside the
    owner, like a closure's. Every site is counted into the owner's ``extras.calls_nested``.
    """
    def fast(call):
        return _resolve(call, modpath, "", imports, modmembers, {}, reexports, graph.nodes)
    # R1-C26: the same union the named-function path uses — a closure's calls must not be
    # resolved by a weaker rule than its neighbours'.
    if resolve is None:
        resolve = (_deep_then_fast(graph, script, target_pkg, fast, modpath, known_modules, imports)
                   if script is not None else fast)
    counts = graph.nodes[owner].extras.setdefault("calls_nested", _new_counts())
    for call in (calls if calls is not None else _own_calls(fnode)):
        target, resolution = resolve(call)
        if not _tally(counts, graph, target, resolution):
            continue
        if target == owner:
            continue  # a closure calling its own enclosing function — recursion, not a dep
        agg = out.setdefault((owner, target), {"resolution": resolution, "shapes": []})
        agg["shapes"].append(_arg_shape(call))


def _emit_nested_calls(graph, nested) -> None:
    """Emit staged nested calls, skipping pairs the owner already calls directly (D3).

    A duplicate ``owner → target`` edge would double-count in every degree/hub metric, so
    an existing direct call wins: the relationship is already recorded, and this would add
    only a weaker-provenance copy of it.
    """
    if not nested:
        return
    existing = {(e.source, e.target) for e in graph.edges if e.type == "calls"}
    for (owner, target) in sorted(nested):
        if (owner, target) in existing:
            continue
        agg = nested[(owner, target)]
        graph.add_edge(Edge("calls", owner, target,
                            extras={"resolution": agg["resolution"], "via": "nested",
                                    **_arg_contract(agg["shapes"])}))
