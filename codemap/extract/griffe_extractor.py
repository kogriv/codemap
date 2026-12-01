"""Python extractor backed by griffe (DESIGN §10.8).

Static analysis only — griffe parses source without importing the target, and
resolves the hard parts for us (signatures, docstrings, __all__ visibility,
base-class / relative-import / re-export resolution — DESIGN §3.1); we consume
that, we don't reinvent it.

Emits (M0 + M1 + M1.5):
- definition nodes (module/class/function/attribute) + `contains` structure;
- `export` edges for re-exports/aliases (module re-exposes a symbol — §2.1);
- `imports` edges between modules (dependency graph — §1, §3.1);
- `inherits` edges (class → base class; external bases flagged — §2);
- `decorated_by` edges (symbol → decorator callable — §2);
- node `extras`: attribute `annotation`, class `is_dataclass`, and dynamic
  `registry` binding (decorator + literal key) for factory/registry wiring (§7).
"""

from __future__ import annotations

import ast
import keyword
import multiprocessing
import os
import sys
from dataclasses import dataclass, field
from pathlib import Path

import griffe

from codemap.extract.attrflow import add_attrflow
from codemap.extract.behavior import add_behavior
from codemap.extract.dataflow import add_dataflow
from codemap.extract.dispatch import (add_dispatch, add_family_links, add_protocol_dispatch,
                                      add_structural_implements)
from codemap.extract.external import stamp_external_overrides
from codemap.extract.gsource import (DOTTED_IMPORT_HINT, NESTED_IMPORT_HINT, deepest_module,
                                     flat_known_modules, flat_resolve, module_file,
                                     module_identity, source_bindings)
from codemap.extract.union import merge_samples
from codemap.provenance import build_provenance
from codemap.model import Edge, Graph, Node, check_routes

# griffe object kinds we turn into definition nodes (aliases handled separately).
_NODE_KINDS = {"module", "class", "function", "attribute"}

#: Why an input file produced no module (R1-C23 / design D2).
SKIP_ENCODING, SKIP_SYNTAX, SKIP_IO, SKIP_UNREAD = "encoding", "syntax", "io", "unread"



@dataclass
class _Walk:
    """What one structural walk accumulates besides nodes and edges."""

    external_bases: dict[str, list[str]] = field(default_factory=dict)
    aliases: list = field(default_factory=list)   # (parent_module, name, target, public, line)
    #: (module_id, target_symbol_path, scope) — scope is "module" or, since R1-C29,
    #: "function" for an import written inside a function body.
    imports: list = field(default_factory=list)
    modules: list = field(default_factory=list)
    layout_imports: list = field(default_factory=list)
    #: canonical real path → the module id that claimed it (R1-C23/D1, symlink cycles)
    claimed: dict = field(default_factory=dict)
    #: module ids skipped because their file was already read under another name
    aliased: list = field(default_factory=list)   # (skipped_id, owner_id)


def _assert_is_the_target(loaded, pkg_dir: Path, module_name: str) -> None:
    """Raise unless what griffe loaded is the directory we were handed (R1-C36).

    Separate from its caller so the decision can be tested on shapes that a single
    ``search_paths`` entry cannot produce end to end. A **namespace package reports a
    list** of directories rather than one path — the shape that once crashed the
    extractor (issue #4) — and a package assembled from several parts is a legitimate
    hit as long as the requested directory is one of them.

    An empty ``loaded`` is not treated as a mismatch: "griffe told us nothing about the
    file" is not "griffe told us the wrong file", and inventing a failure from silence
    is the same error in the other direction.
    """
    candidates = loaded if isinstance(loaded, (list, tuple)) else ([loaded] if loaded else [])
    dirs = {(q if q.is_dir() else q.parent).resolve() for q in map(Path, candidates)}
    if dirs and pkg_dir not in dirs:
        raise ValueError(
            f"resolved `{module_name}` to {', '.join(sorted(str(d) for d in dirs))} but was "
            f"asked for {pkg_dir}. A same-named package is shadowing the target (an "
            "installed copy, or one in the current directory). Build from a different "
            "working directory, or rename the target."
        )


#: How many sibling packages one load may pull in before we stop trying (R1-C57).
_MAX_SIBLING_LOADS = 8


def _load_with_siblings(module_name: str, search_path: Path):
    """``griffe.load`` the target, pulling in siblings its re-exports point at (R1-C57).

    The facade shape — a public package whose whole job is to re-export a private one,
    as ``pytest``/``_pytest`` and ``attrs``/``attr`` do — used to **crash the build**:
    griffe merges a ``.pyi`` beside ``__init__.py``, that merge resolves aliases, and an
    alias into a package nobody loaded raises ``AliasResolutionError``. Exit code 1, no
    graph, for a six-file package that is valid and published.

    An unresolvable re-export is partiality, not a crash. So: load the sibling the alias
    names into the *same* collection and retry. The sibling has to be there — it sits on
    the same search path, which is how Python finds it too — and loading it does not put
    it in the graph: the walk starts from the target's own root, and targets outside it
    stay external, exactly as they were before.

    Returns ``(root, siblings)``; ``siblings`` is what had to be pulled in, and it is
    recorded in the input report so a reader can see the load was not self-contained.
    """
    # R1-C96: `allow_inspection=False` on every load. griffe's default imports a module it
    # cannot read from source (`.so`, `.pyd`, a sourceless `.pyc`), which runs the target's
    # code; codemap promises it never imports the target. griffe now skips such a module
    # (LoadingError, caught per submodule) and `_input_report` lists it as `compiled`.
    collection = griffe.ModulesCollection()
    siblings: list[str] = []
    for _ in range(_MAX_SIBLING_LOADS + 1):
        try:
            return griffe.load(module_name, search_paths=[str(search_path)],
                               try_relative_path=False, allow_inspection=False,
                               modules_collection=collection), siblings
        except griffe.AliasResolutionError as exc:
            top = exc.alias.target_path.split(".")[0]
            if top == module_name or top in siblings:
                raise                      # retrying would loop on the same alias
            if not _package_on_path(top, search_path):
                raise ValueError(
                    f"`{module_name}` re-exports `{exc.alias.target_path}`, and "
                    f"`{top}` is not beside it in {search_path}. Either this is the "
                    f"facade layout (a public package re-exporting a private one): build "
                    f"from a tree that holds both, or point codemap at the implementation "
                    f"package instead. Or the package imports `{top}` through sys.path "
                    f"(a script layout, where `{top}` sits somewhere inside the tree): "
                    f"codemap does not build that layout yet (R1-C94)."
                ) from exc
            griffe.load(top, search_paths=[str(search_path)], try_relative_path=False,
                        allow_inspection=False, modules_collection=collection)
            siblings.append(top)
    raise ValueError(
        f"`{module_name}` still had unresolved re-exports after loading "
        f"{len(siblings)} sibling package(s): {', '.join(siblings)}."
    )


def _package_on_path(name: str, search_path: Path) -> bool:
    """True when ``name`` is importable as a package/module from ``search_path``."""
    d = search_path / name
    return (d / "__init__.py").is_file() or (d / "__init__.pyi").is_file() \
        or (search_path / f"{name}.py").is_file() or (search_path / f"{name}.pyi").is_file()


def _importable_name(name: str) -> bool:
    return name.isidentifier() and not keyword.iskeyword(name)


def _visit_source(name: str, path: Path, parent, root):
    """Read one source file into a griffe module under ``parent``; None if it cannot be read
    (it then keeps its ``skipped`` entry with the reason ``_skip_reason`` finds)."""
    try:
        code = path.read_text(encoding="utf-8")
        # R1-C109 D1: griffe's loader stores the text before it visits a file (`loader.py`, the
        # `lines_collection[module_path] = …` line); `griffe.visit` does not. Without it the module's
        # `source` is empty and every pass that reads it — function-local, class-body, TYPE_CHECKING and
        # dotted imports — silently finds nothing in a namespace subpackage.
        root.lines_collection[path] = code.splitlines(keepends=False)
        return griffe.visit(name, path, code, parent=parent,
                            lines_collection=root.lines_collection,
                            modules_collection=root.modules_collection)
    except (OSError, UnicodeDecodeError, SyntaxError, ValueError):
        return None


def _load_namespace_subdirs(root, pkg_dir: Path) -> None:
    """Load the namespace subpackages griffe leaves out (R1-C94 / design D1).

    griffe does not load a directory without ``__init__.py`` below a regular package: its
    author treats that as a user error or a folder of scripts (comment in griffe's
    ``_load_submodule``). Python 3 imports it as a namespace subpackage (PEP 420), and
    research code is laid out that way all the time; codemap used to drop every module in
    it, with an ``unread`` entry. Here such a directory becomes a namespace module and each
    importable ``.py`` in it is read with ``griffe.visit`` — static, public API, no import.
    A directory whose name is not an identifier (``my-dir``) and a file stem with a dot (``a.b.py``) stay
    out; any other file is read, as griffe reads it in a regular package (R1-C109 D2).
    """
    seen: set[str] = set()

    def walk(module, directory: Path) -> None:
        real = os.path.realpath(directory)
        if real in seen:
            return
        seen.add(real)
        for child in sorted(directory.iterdir()):
            name = child.name
            if child.is_dir():
                if name == "__pycache__" or name.startswith(".") or not _importable_name(name):
                    continue
                member = module.members.get(name)
                if member is None:
                    if not any(child.rglob("*.py")):
                        continue
                    init = child / "__init__.py"
                    sub = (_visit_source(name, init, module, root) if init.is_file()
                           else griffe.Module(name, filepath=[child], parent=module,
                                              lines_collection=root.lines_collection,
                                              modules_collection=root.modules_collection))
                    if sub is None:
                        continue
                    module.set_member(name, sub)
                    walk(sub, child)
                elif not member.is_alias and member.is_module:
                    walk(member, child)
            elif child.suffix == ".py" and child.stem != "__init__":
                stem = child.stem
                # R1-C109 D2: files as griffe reads them in a regular package — any stem without a dot
                # (`0001_initial.py` included; Django imports it by `import_module`). Directories keep
                # the identifier rule above: griffe never loads a directory without `__init__.py`.
                if "." in stem or stem in module.members:
                    continue
                sub = _visit_source(stem, child, module, root)
                if sub is not None:
                    module.set_member(stem, sub)

    walk(root, pkg_dir)


def build_structural(package_path: str | Path):
    """The cheap, deterministic base: griffe load + definition nodes + structural
    edges (contains / imports / inherits / decorated_by / export). No behavioral
    layer. Shared by :func:`extract` and the incremental path (R1-C9), which both
    add the (expensive, tier-sensitive) behavioral passes on top.

    Returns ``(graph, root, module_name, search_path)``.
    """
    pkg_dir = Path(package_path).resolve()
    if not pkg_dir.is_dir():
        raise NotADirectoryError(f"Not a package directory: {pkg_dir}")

    module_name = pkg_dir.name
    search_path = pkg_dir.parent
    # R1-C36: `try_relative_path` (griffe's default) reinterprets the module *name* as a
    # path relative to the current directory, and that wins over `search_paths`. Run from
    # a repo whose root holds `pkg/`, `build /elsewhere/pkg` then silently analysed the
    # local `pkg` — same shape of answer, different code. We always know the directory we
    # were handed, so the name must resolve through `search_paths` and nowhere else.
    root, siblings = _load_with_siblings(module_name, search_path)
    # Defence in depth: whatever the finder does next (a .pth file, a namespace package,
    # a future default), a graph must describe the directory that was asked for. A wrong
    # answer here is invisible downstream — it is well-formed, complete and about the
    # wrong tree — so it fails loudly instead.
    _assert_is_the_target(getattr(root, "filepath", None), pkg_dir, module_name)
    # R1-C94 / design D1: griffe skips a directory without __init__.py inside a regular
    # package on purpose; Python imports it as a namespace subpackage. Read those too.
    _load_namespace_subdirs(root, pkg_dir)

    graph = Graph(target=module_name)
    walk = _Walk()

    _collect(graph, root, search_path, module_name, walk)
    known = flat_known_modules(graph, module_name,
                               [obj.canonical_path for obj in walk.modules],
                               aliases=(f"{mid}.{name}" for mid, name, *_ in walk.aliases),
                               structural=True)
    for obj in walk.modules:
        _collect_imports(obj, walk, known.same_name)
    ambiguities = _resolve_edges(graph, module_name, walk, known)
    stamp_external_overrides(graph, walk.external_bases, search_path)
    # R1-C23/D2: an input the extractor could not read used to vanish without a word,
    # and the graph then reported on a tree it had not fully seen. Record what was
    # missed *in the artifact*, so a consumer holding only the graph is told.
    graph.provenance = {"inputs": _input_report(graph, pkg_dir, search_path, walk)}
    if ambiguities:
        graph.provenance["inputs"]["ambiguous_imports"] = ambiguities
    return graph, root, module_name, search_path


def add_behavioral_layer(graph, root, module_name, search_path, *, deep: bool,
                         behavior_only=None, attr_only=None) -> None:
    """Add every behavioral pass on top of a structural base (in the fixed order).

    ``behavior_only`` / ``attr_only`` (module-path sets) restrict the two expensive
    jedi-sensitive passes to those modules — the incremental hook (R1-C9). The cheap,
    tier-independent passes (dispatch / family / dataflow) always run whole.
    """
    # M4/M5: call-graph + control skeleton (deep=jedi type inference).
    add_behavior(graph, root, module_name, deep=deep, search_path=search_path,
                 only=behavior_only)
    # M7: bridge factory/registry dispatch seams using the M1.5 registry table.
    add_dispatch(graph, root, module_name)
    # M9 (F4): link registry-family members to the Protocol they satisfy.
    add_family_links(graph)
    # R1-C81: structural implementers (names + parameters), then Protocol dispatch.
    add_structural_implements(graph)
    add_protocol_dispatch(graph)
    # M12 (F6): column/string-key dataflow (reads/writes on `df['col']`).
    add_dataflow(graph, root, module_name)
    # R1-C20 (issue #1): attribute-access edges (accesses: function → attribute).
    add_attrflow(graph, root, module_name, deep=deep, search_path=search_path,
                 only=attr_only)


def _sample_worker(package_path: str, deep: bool, only=None) -> dict:
    """One extraction in a child interpreter; returns the graph as a dict (R1-C45).

    ``only`` (a set of module paths) restricts the two jedi passes to those modules —
    the incremental hook (R1-C9), so a chain can resample just what a tick touched
    (R1-C47). The structural base is rebuilt in every worker regardless: cheap,
    deterministic, and cheaper than shipping it across processes.
    """
    graph, root, module_name, search_path = build_structural(package_path)
    add_behavioral_layer(graph, root, module_name, search_path, deep=deep,
                         behavior_only=only, attr_only=only)
    return graph.to_dict()


def collect_samples(package_path, *, deep: bool, runs: int,
                    workers: int | None = None, only=None) -> list[Graph]:
    """``runs`` independent samples of ``package_path``, each in a fresh interpreter.

    Lives here, beside the two functions the worker calls, so ``extract/union.py`` stays
    a pure merge and the import graph stays acyclic — codemap's own ``no_lazy_cycles``
    contract caught the first draft, which reached back from ``union`` with a
    function-local import. ``workers`` bounds concurrency (default: the machine's core
    count, capped at ``runs``). Spawn, not fork: a forked child would inherit exactly the
    state that makes an in-process repeat correlate with the pass before it.
    """
    ctx = multiprocessing.get_context("spawn")
    procs = max(1, min(runs, workers or os.cpu_count() or 1))
    with ctx.Pool(processes=procs) as pool:
        dicts = pool.starmap(_sample_worker,
                             [(str(package_path), deep, set(only) if only else None)] * runs)
    samples = []
    for d in dicts:
        g = Graph.from_dict(d)
        g.loaded_schema = None  # a fresh build, not a file — keep schema_diagnostic quiet
        samples.append(g)
    return samples


def extract(package_path: str | Path, *, deep: bool = False, repeat: int = 1) -> Graph:
    """Build a code graph from a Python package directory.

    ``deep=True`` runs the jedi-backed call resolver (M5) — richer call-graph
    (local-variable type inference) at ~1 min build cost; default is the fast
    ast tier (sub-second). See ``extract/behavior.py``.

    ``repeat=N`` (R1-C45) builds N samples — **each in a fresh interpreter**, the
    regime whose recovery share was measured; in-process repeats come in correlated
    streaks (see ``extract/union.py``) — and unions them: a deep build is one sample
    of jedi's bounded inference, and an edge seen in fewer than N runs carries
    ``extras.seen``.
    """
    if repeat > 1:
        graph, stats = merge_samples(collect_samples(package_path, deep=deep, runs=repeat))
    else:
        graph, root, module_name, search_path = build_structural(package_path)
        add_behavioral_layer(graph, root, module_name, search_path, deep=deep)
        stats = {"runs": 1}
    # R1-C25: even a library-built graph says which tool and which tier made it. The
    # input identity (scope_id, source commit) is added by whoever resolved the scope —
    # `extract` deliberately does not hash the tree a second time.
    graph.provenance = build_provenance(tier="deep" if deep else "fast",
                                        inputs=graph.provenance.get("inputs"),
                                        samples=stats)
    check_routes(graph)       # R1-C91 D2: every build guards the route table
    return graph


# -- pass 1: definition nodes + contains/inherits/decorated_by, collect aliases/imports --

def _enumerate_sources(pkg_dir: Path) -> list[Path]:
    """Every ``.py`` under the package, each real file once (R1-C23 / design D1+D2).

    Symlinks *are* followed — a symlinked source directory is a legitimate layout — but a
    directory whose real path was already walked is not re-entered, which is what keeps a
    ``loop -> .`` link from generating an unbounded tree. Deterministic order.
    """
    out: list[Path] = []
    seen: set[str] = set()
    for dirpath, dirnames, filenames in os.walk(pkg_dir, followlinks=True):
        real = os.path.realpath(dirpath)
        if real in seen:
            dirnames[:] = []
            continue
        seen.add(real)
        dirnames[:] = sorted(d for d in dirnames if d != "__pycache__")
        out.extend(Path(dirpath) / n for n in sorted(filenames) if n.endswith(".py"))
    return out


#: Module files griffe could only import, never read (R1-C96). `.pyc` in `__pycache__` is
#: a cache of a `.py` and is not a module of its own.
_COMPILED_SUFFIXES = (".so", ".pyd", ".pyc")


def _compiled_without_source(pkg_dir: Path, root: Path) -> list[str]:
    """Compiled module files inside the package with no ``.py`` of the same module beside
    them (R1-C96 / design D2). codemap never imports the target, so each is a module the
    graph does not contain. A compiled copy beside its source is not listed: the module is
    built from the source.
    """
    out = []
    seen: set[str] = set()
    for dirpath, dirnames, filenames in os.walk(pkg_dir, followlinks=True):
        real = os.path.realpath(dirpath)
        if real in seen:
            dirnames[:] = []
            continue
        seen.add(real)
        dirnames[:] = sorted(d for d in dirnames if d != "__pycache__")
        names = set(filenames)
        for n in sorted(filenames):
            if not n.endswith(_COMPILED_SUFFIXES):
                continue
            stem = n.split(".", 1)[0]          # md.cp38-win32.pyd -> md
            if f"{stem}.py" in names or f"{stem}.pyi" in names:
                continue
            out.append(_rel(Path(dirpath) / n, root))
    return out


def _skip_reason(path: Path) -> str:
    """Why this file produced no module — asked only of files that produced none."""
    try:
        src = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return SKIP_ENCODING
    except OSError:
        return SKIP_IO
    try:
        ast.parse(src)
    except (SyntaxError, ValueError):
        return SKIP_SYNTAX
    return SKIP_UNREAD          # parses here but griffe produced nothing — say so plainly


def _input_report(graph, pkg_dir: Path, root: Path, walk) -> dict:
    """What the walk read, and what it could not (R1-C23 / design D2).

    Lives in the graph's ``provenance`` rather than in a sidecar because a consumer
    holding only ``graph.json`` is exactly the one who must be told that the tree was
    read incompletely. Paths are relative to the search root — the artifact travels.
    """
    files = _enumerate_sources(pkg_dir)
    have = {n.file for n in graph.nodes.values() if n.kind == "module" and n.file}
    py = sorted(_rel(f, root) for f in files)
    skipped = [{"path": rel, "reason": _skip_reason(root / rel)}
               for rel in py if rel not in have]
    report: dict = {"python_files": len(py)}
    if skipped:
        report["skipped"] = skipped
    compiled = _compiled_without_source(pkg_dir, root)
    if compiled:
        report["compiled"] = compiled
    if walk.aliased:
        report["aliased_modules"] = [
            {"id": mid, "same_as": owner} for mid, owner in sorted(walk.aliased)
        ]
    return report


def _source_import_targets(module, layout=None, layout_imports=None):
    """``([(target, scope)], eager targets, griffe heads to drop)`` — the imports griffe's
    module-level map does not carry, the targets it carries correctly, and the entries it
    carries wrongly.

    Two families, one traversal, one parse — griffe records neither, and both used to be
    invisible to the import graph:

    - **`from X import *`** at module level (R1-C23 / design D3). griffe expands it into
      member aliases but records no import, so the dependency itself vanished — the least
      explicit dependency in the language and the one most worth surfacing. Scope
      ``"module"``: it runs at import time.
    - **imports written inside a function** (R1-C29 / issue #11) → scope ``"function"``.
      They do not run at import time. This is the construct a developer uses to break an
      import cycle, so the edges that were missing were exactly the ones most likely to
      close one — the blind spot was anti-correlated with the question.
    - **imports written in a class body** → scope ``"module"``. They run at
      class-definition time, i.e. at import time, so they are ordinary eager dependencies
      and *can* close a real import cycle. griffe does not record them either (measured).
    - **imports under `if TYPE_CHECKING:`** (R1-C48 / issue #18) → scope
      ``"type_checking"``. griffe *does* record these, as module-level — it has no notion
      of a condition that is always false at run time — so the second value returned is
      the set of targets imported at plain module level: the caller demotes griffe's entry
      for a target that appears only under ``TYPE_CHECKING``.
    - **dotted `import a.b.c` at module level** (R1-C68, design ``dotted_imports.md``).
      griffe records the *bound name*, ``{"a": "a"}``, so the edge went to the root package
      and a contract banning ``core → analysis`` passed over ``import pkg.analysis.b``. The
      full name is recorded here, scope ``"module"``; the third value returned is the heads
      griffe's entry should be dropped for — bound by dotted imports only, never by a plain
      ``import a`` (D2). Under ``TYPE_CHECKING`` the full name already came out of this
      pass; the head griffe filed beside it was left behind as an *eager* edge to ``a``.

    Cost discipline, and it is not theoretical: the first version of this walked every
    function's subtree separately, which is quadratic in nesting and cost the dogfood
    target **4 seconds of a 7-second build**. One pre-order descent that carries the
    current scope is linear, and the substring gate keeps a file without the word
    ``import`` from being parsed at all. ``module.source`` is already in griffe's cache;
    the parse is the expense, so it happens once per module for both families.
    """
    try:
        src = module.source
    except Exception:                       # no source (namespace dir, synthetic)
        return [], set(), set()
    if layout is None and not (NESTED_IMPORT_HINT.search(src) or DOTTED_IMPORT_HINT.search(src)):
        return [], set(), set()
    if layout is not None and ("import" not in src or module_file(module) is None):
        return [], set(), set()
    try:
        tree = ast.parse(src)
    except (SyntaxError, ValueError):
        return [], set(), set()              # unreadable: D2's report owns this file
    modpath = module.canonical_path
    f = module_file(module)
    is_pkg = f is not None and f.name == "__init__.py"
    base = modpath.split(".") if is_pkg else modpath.split(".")[:-1]

    def resolve(node: ast.ImportFrom) -> str:
        if node.level:
            anchor = base[:len(base) - (node.level - 1)]
            return ".".join(anchor + ([node.module] if node.module else []))
        return node.module or ""

    out: list[tuple[str, str]] = []
    eager: set[str] = set()   # targets imported at plain module level (griffe has them)
    # R1-C68/D2: heads griffe records for module-level `import a.b.c` (it files the bound
    # name), against heads a plain `import a` really binds. Only the difference is dropped.
    dotted_heads: set[str] = set()
    plain_heads: set[str] = set()

    def note_heads(names) -> None:
        for a in names:
            if a.asname is not None:
                continue                     # `import a.b as x`: griffe records a.b, correctly
            if "." in a.name:
                dotted_heads.add(a.name.split(".", 1)[0])
            else:
                plain_heads.add(a.name)

    def visit(node, scope: str | None) -> None:
        """``scope`` is None at module level (griffe has those), else
        module|function|type_checking."""
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                visit(child, "function")
            elif isinstance(child, ast.ClassDef):
                # A class body runs at import time — unless we are already inside a
                # function, in which case the whole thing does not.
                visit(child, "function" if scope == "function" else "module")
            elif isinstance(child, ast.If) and scope in (None, "type_checking") \
                    and (tc := _type_checking_branches(child)) is not None:
                # R1-C48 (issue #18): `if TYPE_CHECKING:` never runs. Its body is a third
                # scope; its `else` is ordinary module level. Inside a function the whole
                # `if` is function-local already and is not looked at.
                body_scope, else_scope = tc
                for stmt in child.body:
                    visit_stmt(stmt, body_scope if body_scope else scope)
                for stmt in child.orelse:
                    visit_stmt(stmt, else_scope if else_scope else scope)
            elif isinstance(child, (ast.Import, ast.ImportFrom)):
                names = child.names
                if layout is not None:
                    bindings = list(source_bindings(child, modpath, f.name))
                    if bindings:
                        names = []
                        for alias, binding in zip(child.names, bindings):
                            if layout.applies(binding):
                                layout_imports.append((binding, scope, child.lineno))
                            else:
                                names.append(alias)
                if isinstance(child, ast.Import):
                    if scope in (None, "type_checking"):
                        note_heads(names)
                    if scope is not None:
                        out.extend((a.name, scope) for a in names)
                    else:
                        eager.update(a.name for a in names)
                        out.extend((a.name, "module") for a in names
                                   if a.asname is None and "." in a.name)
                    continue
                if not names:
                    continue
                target = resolve(child)
                if not target:
                    continue
                star = any(a.name == "*" for a in names)
                if scope is None:
                    if star:
                        out.append((target, "module"))
                    eager.add(target)
                    eager.update(f"{target}.{a.name}" for a in names if a.name != "*")
                    continue
                out.append((target, scope))
                out.extend((f"{target}.{a.name}", scope)
                           for a in names if a.name != "*")
            else:
                visit(child, scope)

    def visit_stmt(stmt, scope: str | None) -> None:
        """Route one statement through ``visit`` as if it were the only child."""
        holder = ast.Module(body=[stmt], type_ignores=[])
        visit(holder, scope)

    visit(tree, None)
    return out, eager, dotted_heads - plain_heads


def _type_checking_branches(node: ast.If) -> tuple[str | None, str | None] | None:
    """``(scope of body, scope of else)`` for a recognised ``TYPE_CHECKING`` test, else None.

    Recognised, narrowly (design D3): the bare name ``TYPE_CHECKING``, any attribute named
    ``TYPE_CHECKING`` (``typing.TYPE_CHECKING``, ``t.TYPE_CHECKING``), and ``not`` of either,
    which swaps the branches. A compound test (``TYPE_CHECKING or X``) is *not* recognised
    and stays eager: a condition the tool cannot read is judged strictly, never leniently.
    ``None`` in a slot means "the enclosing scope" (module level).
    """
    test, negated = node.test, False
    if isinstance(test, ast.UnaryOp) and isinstance(test.op, ast.Not):
        test, negated = test.operand, True
    is_tc = ((isinstance(test, ast.Name) and test.id == "TYPE_CHECKING")
             or (isinstance(test, ast.Attribute) and test.attr == "TYPE_CHECKING"))
    if not is_tc:
        return None
    return (None, "type_checking") if negated else ("type_checking", None)


def _collect_imports(obj, walk, layout):
    # R1-C23/D3 (star imports) + R1-C29 (function-local and class-body imports) +
    # R1-C48 (`if TYPE_CHECKING:`): everything griffe's module-level map does not
    # carry, or carries under the wrong scope, in one parse.
    bindings = []
    nested, eager, dotted_only = (_source_import_targets(obj, layout, bindings)
                                  if layout else _source_import_targets(obj))
    replaced = {(b.head, b.griffe_target) for b, scope, _ in bindings
                if scope in (None, "type_checking")}
    type_checking = {tgt for tgt, scope in nested if scope == "type_checking"}
    # R1-C56/D1: a `.pyi` is a declaration — Python never executes it, so *none* of
    # its imports run, whatever they look like. Recorded as a fourth scope rather
    # than borrowed from `type_checking`: the mechanism is a different one, and the
    # cycle classes are named by mechanism.
    stub = _is_stub(obj)
    walk.layout_imports.extend((obj.canonical_path, b, scope, line, stub)
                               for b, scope, line in bindings)
    for name, tgt in (obj.imports or {}).items():
        if (name, tgt) in replaced:
            continue
        if name == tgt and tgt in dotted_only:
            # R1-C68/D2: the bound name of `import a.b.c`, not a dependency on `a`;
            # the full name came from the AST pass above.
            continue
        # griffe files an import under `if TYPE_CHECKING:` as module-level; it never
        # runs. Demote it unless the same target is also imported eagerly (D2).
        scope = "type_checking" if tgt in type_checking and tgt not in eager else "module"
        walk.imports.append((obj.canonical_path, tgt, "stub" if stub else scope))
    for tgt, scope in nested:
        walk.imports.append((obj.canonical_path, tgt, "stub" if stub else scope))


def _collect(graph, obj, root, target_pkg, walk) -> None:
    if obj.kind.value == "module":
        _claim(obj, walk)  # the root claims its own path before any member is walked
        _add_node(graph, obj, root)
        walk.modules.append(obj)
    for name, member in obj.members.items():
        if member.is_alias:
            # capture ALL re-exports (public flag kept) — a symbol can be importable
            # via a module without being in its __all__ (e.g. bquant.analysis.zones
            # re-exports analyze_zones but its __all__ lists only the legacy API).
            walk.aliases.append(
                (obj.canonical_path, name, member.target_path, member.is_public, member.alias_lineno)
            )
            continue
        if member.kind.value not in _NODE_KINDS:
            continue
        # R1-C23/D1: a directory symlink into its own ancestry makes the same file
        # reachable under unboundedly many names. Refuse the second name — before the
        # `contains` edge, or the graph keeps an edge to a node that is never added.
        if member.kind.value == "module" and not _claim(member, walk):
            continue
        if member.kind.value != "module":  # modules add themselves in the branch above
            _add_node(graph, member, root)
        graph.add_edge(Edge("contains", obj.canonical_path, member.canonical_path))
        _emit_decorated_by(graph, member)
        if member.kind.value == "class":
            _emit_inherits(graph, member, target_pkg, walk)
        if member.kind.value in {"module", "class"}:
            _collect(graph, member, root, target_pkg, walk)


def _claim(module, walk) -> bool:
    """Claim a module's real path for it; False when another module already holds it.

    The survivor is whichever module the walk reached first — the walk descends from the
    package root, so that is always the shallower, real name (``hardpkg.api`` over
    ``hardpkg.loop.api``). A module with no resolvable path cannot be proven a duplicate
    and is always kept: omitting real code is the worse error.
    """
    key = module_identity(module)
    if key is None:
        return True
    owner = walk.claimed.get(key)
    if owner is None:
        walk.claimed[key] = module.canonical_path
        return True
    if owner == module.canonical_path:
        return True
    walk.aliased.append((module.canonical_path, owner))
    return False


# -- semantic edges resolvable inline (griffe gives absolute targets) --------

def _emit_inherits(graph, cls, target_pkg, walk) -> None:
    """One `inherits` edge per base; griffe resolves the base to a canonical path."""
    for base in getattr(cls, "bases", None) or []:
        target = getattr(base, "canonical_path", None) or str(base)
        internal = target == target_pkg or target.startswith(target_pkg + ".")
        if not internal and "." in target and getattr(base, "reference_path", None) == target:
            walk.external_bases.setdefault(cls.canonical_path, []).append(target)
        graph.add_edge(
            Edge(
                "inherits",
                cls.canonical_path,
                target,
                extras={} if internal else {"external": True},
            )
        )


def _emit_decorated_by(graph, obj) -> None:
    """One `decorated_by` edge per decorator (target = its callable path)."""
    for name in _decorator_names(obj):
        graph.add_edge(Edge("decorated_by", obj.canonical_path, name))


# -- pass 2: resolve export + import edges against known nodes ----------------

#: How strongly an import scope reaches its target: an edge carries the strongest (R1-C29
#: D2, R1-C48 D2). ``module`` runs at import time, ``function`` when the function runs,
#: ``type_checking`` never. A pair reached by both a function-local and a ``TYPE_CHECKING``
#: import is a **function-local** dependency: it can execute, and labelling it by the
#: import that cannot would let a tree launder runtime coupling into the type layer
#: (R1-C49, and the test that says so).
_SCOPE_RANK = {"module": 0, "function": 1, "type_checking": 2, "stub": 3}


def _resolve_edges(graph, target_pkg, walk, known_modules):
    imports = walk.imports
    module_ids = sorted(
        (n.id for n in graph.nodes.values() if n.kind == "module"), key=len, reverse=True
    )

    root_node = graph.nodes.get(target_pkg)
    # R1-C72 (design ``flat_inference_in_packages.md`` D1, revised): the flat inference is for
    # a directory that is itself on sys.path. The evidence is a bare import that can only be a
    # sibling — it names a module beside the importer (not the importer itself) and is no
    # standard-library name. With it, siblings shadow the stdlib too and every bare import is
    # rewritten; without it, `import warnings` beside `_pytest/warnings.py` is the standard
    # library and nothing is. A namespace root needs no evidence. Decided from the collected
    # imports before anything is emitted, so edge order is kept.
    flat_ok = (root_node is not None and root_node.file is None) or any(
        (sib := _flat_sibling(src, t, known_modules)) is not None and sib != src
        and t.split(".", 1)[0] not in sys.stdlib_module_names
        for src, t, _scope in imports
        if not (t == target_pkg or t.startswith(target_pkg + ".")))
    resolved = []
    alias_bindings = {}
    stars = {}
    ambiguities = set()
    for src, binding, scope, line, stub in walk.layout_imports:
        dep, target, inferred, candidates = known_modules.same_name.resolve(binding)
        if candidates:
            ambiguities.add((src, binding.target, candidates))
        if dep in known_modules:
            resolved.append((src, dep, "stub" if stub else scope or "module", inferred))
        if scope in (None, "type_checking"):
            if binding.name == "*":
                stars[src, line] = (binding.target, target, inferred)
            else:
                alias_target = target
                if target and binding.name != binding.head:
                    alias_target = known_modules.same_name.inner if inferred else target_pkg
                alias_bindings[src, binding.head, binding.griffe_target, line] = (
                    alias_target, inferred)

    for parent_module, name, target_path, is_public, line in walk.aliases:
        extras = {"as": name, "public": is_public}
        binding = alias_bindings.get((parent_module, name, target_path, line))
        if binding is None and (star := stars.get((parent_module, line))):
            original, target, inferred = star
            if target_path.startswith(original + "."):
                binding = (target + target_path[len(original):] if target else "", inferred)
        if binding is not None:
            target_path, inferred = binding
            if not target_path:
                continue
            if inferred:
                extras["resolution"] = "flat"
        if not (target_path == target_pkg or target_path.startswith(target_pkg + ".")):
            # R1-C30-f1: the same flat-layout blind spot pass B fixes for `imports`, on
            # the re-export side. `from inner import helper` in a flat tree records the
            # source-literal `inner.helper`, indistinguishable from `pandas.DataFrame`
            # here — so every re-export in such a tree was filed as external and produced
            # no edge at all. Same narrow gate as pass B: only when the head names a
            # module sitting beside the re-exporter, and labelled as the inference it is.
            if not flat_ok or _flat_sibling(parent_module, target_path, known_modules) is None:
                # R1-C57: `import numpy as np` is not this package's API and stays out.
                # A **public** alias to an outside definition is the opposite case: it is
                # exactly what the package exposes, and dropping it made the facade layout
                # (`pytest` re-exporting 90 names from `_pytest`) report a public surface
                # of one symbol. Kept, with the target left as written and marked external
                # — the definition is outside this graph, and the edge says so rather than
                # pretending to resolve it.
                if not is_public:
                    continue
                extras["external"] = True
                graph.add_edge(Edge("export", parent_module, target_path, extras=extras))
                continue
            target_path = f"{parent_module.rsplit('.', 1)[0]}.{target_path}"
            extras["resolution"] = "flat"
        graph.add_edge(Edge("export", parent_module, target_path, extras=extras))

    for src_module, target_path, scope in imports:
        internal = target_path == target_pkg or target_path.startswith(target_pkg + ".")
        # R1-C21: retry bare names beside the importer when the flat gate applies.
        if internal:
            tgt_module = _containing_module(target_path, module_ids)
        else:
            tgt_module = _flat_sibling(src_module, target_path, known_modules) if flat_ok else None
        if tgt_module is not None:
            resolved.append((src_module, tgt_module, scope, not internal))

    def priority(entry):
        rank, inferred = _SCOPE_RANK[entry[2]], entry[3]
        # An eager same-name binding remains eager alongside a type-only exact
        # statement. Outside this layout retain the original exact-then-flat order.
        return (rank, inferred) if known_modules.same_name else (inferred, rank)

    seen: set[tuple[str, str]] = set()
    for src_module, tgt_module, scope, inferred in sorted(resolved, key=priority):
        key = (src_module, tgt_module)
        if tgt_module == src_module or key in seen:
            continue
        seen.add(key)
        extras = {"scope": scope} if scope != "module" else {}
        if inferred:
            extras["resolution"] = "flat"
        graph.add_edge(Edge("imports", src_module, tgt_module, extras=extras))

    return [{"source": src, "target": target, "candidates": list(candidates)}
            for src, target, candidates in sorted(ambiguities)]


def _flat_sibling(src_module: str, target_path: str, known_modules: set[str]) -> str | None:
    """The flat-layout sibling of ``src_module`` named by ``target_path``, or None.

    Deliberately narrow (design D2): it only ever sees targets that resolved to nothing
    as package-qualified, and it only fires when the target's head names a module sitting
    **beside the importer**. Measured on two real packages (codemap, bquant): fires zero
    times, so a correctly-laid-out package cannot be disturbed by it.
    """
    # R1-C94: the gate is the head (D2: beside the importer; D3: on a namespace root, directly
    # under the root); the answer is the deepest module the path names.
    # `from engine.dataset import get` depends on `engine.dataset`, not on `engine`.
    full = flat_resolve(target_path, src_module, known_modules)
    if full is None:
        return None
    anchor_len = len(full) - len(target_path)            # "<parent-or-root>."
    return deepest_module(full, full[:anchor_len] + target_path.split(".", 1)[0], known_modules)


def _containing_module(symbol_path: str, module_ids: list[str]) -> str | None:
    """Longest module-id that is a prefix of (or equals) the symbol path."""
    for mid in module_ids:  # already sorted longest-first
        if symbol_path == mid or symbol_path.startswith(mid + "."):
            return mid
    return None


# -- node building (M0 + M1.5 extras) ----------------------------------------

def _add_node(graph, obj, root) -> None:
    decorators = _decorator_names(obj)
    graph.add_node(
        Node(
            id=obj.canonical_path,
            kind=obj.kind.value,
            file=_rel(module_file(obj), root),  # None for a namespace dir (R1-C21)
            lineno=getattr(obj, "lineno", None),
            endlineno=getattr(obj, "endlineno", None),
            signature=_signature(obj),
            docstring=obj.docstring.value if obj.docstring else None,
            visibility="public" if obj.is_public else "private",
            decorators=decorators,
            is_deprecated=any(d.split(".")[-1] == "deprecated" for d in decorators),
            extras=_stub_marked(_extras(obj, decorators), obj),
        )
    )


def _is_stub(obj) -> bool:
    """True when ``obj`` lives in a ``.pyi`` — a declaration Python never executes."""
    f = module_file(obj)
    return f is not None and f.suffix == ".pyi"


def _stub_marked(extras: dict, obj) -> dict:
    """Label a symbol that exists only in a ``.pyi`` stub (R1-C23 / design D5).

    A stub-only module has no runtime counterpart, so its symbols are declarations, not
    code. Labelling beats both alternatives: dropping them loses the declared surface of
    a stubs distribution, and leaving them unmarked presents a function that does not
    exist as if it did. Consumers that reason about execution (dead-code) exclude them.
    """
    if _is_stub(obj):
        extras = {**extras, "stub": True}
    return extras


def _extras(obj, decorators) -> dict:
    """Language-specific facts kept off the neutral core (DESIGN §2)."""
    extras: dict = {}
    kind = obj.kind.value
    if kind == "attribute" and getattr(obj, "annotation", None) is not None:
        extras["annotation"] = str(obj.annotation)  # e.g. "List[ZoneInfo]" (CM-01)
    if kind == "function":
        # structured param/return types — basis for type-flow (M4) and CM-03.
        params = [
            {"name": p.name, "type": str(p.annotation)}
            for p in obj.parameters
            if p.annotation is not None
        ]
        if params:
            extras["params"] = params
        if obj.returns is not None:
            extras["returns"] = str(obj.returns)
    if kind == "class":
        if any(d.split(".")[-1] == "dataclass" for d in decorators):
            extras["is_dataclass"] = True  # CM-02
        binding = _registry_binding(obj)  # CM-07: @Registry.register('key')
        if binding is not None:
            extras["registry"] = binding
    return extras


def _registry_binding(obj) -> dict | None:
    """Dynamic registration via a decorator call with a literal string key.

    Turns ``@ZoneDetectionRegistry.register('zero_crossing', ...)`` into
    ``{"decorator": "...register", "key": "zero_crossing"}`` so factory/registry
    wiring is queryable instead of hidden in a decorator string (DESIGN §7).
    """
    for d in getattr(obj, "decorators", []) or []:
        path = getattr(d, "callable_path", None)
        value = getattr(d, "value", None)
        if path is None or "register" not in str(path).lower():
            continue
        args = getattr(value, "arguments", None)
        if not args:
            continue
        first = args[0]  # griffe gives a string-literal arg as quoted source text
        if isinstance(first, str) and len(first) >= 2 and first[0] in "'\"":
            key = first.strip("'\"")
            if key:
                return {"decorator": str(path), "key": key}
    return None


def _param(p, *, bare: bool = False) -> str:
    """One parameter, PEP8-spaced: ``x=1`` bare, ``x: int = 1`` annotated.

    ``bare`` is for ``*args`` / ``**kwargs``, where griffe reports a default of
    ``()`` / ``{}``. That default is the collection the callee receives, not
    something written in the source, and printing it invents an argument.
    """
    s = p.name
    if p.annotation is not None:
        s += f": {p.annotation}"
    if not bare and p.default is not None:
        s += f" = {p.default}" if p.annotation is not None else f"={p.default}"
    return s


def _signature(obj) -> str | None:
    """The declared signature, as written — including parameter *kind*.

    R1-C34. The first version of this dropped kind entirely: `*args` came out as a
    parameter named `args` with a default of `()`, `**kw` as `kw={}`, and both `/`
    and the bare `*` marker vanished. So `def h(*args, **kw)` — accepts anything —
    and `def h(args=(), kw={})` — two optional positionals — rendered to the same
    string, and `def f(a, b)` -> `def f(a, *, b)`, which breaks every positional
    caller, was invisible to `apidiff` because both sides rendered `f(a, b)`.

    The string is consumed by `report api-surface`, `apidiff` (which re-parses it as
    `def <sig>: ...`), the exports, and — since R1-C33 — the `query` dossier. All
    four were reading a signature that could not be called.
    """
    if obj.kind.value != "function":
        return None
    params = list(obj.parameters)
    kinds = [getattr(p.kind, "name", "positional_or_keyword") for p in params]
    parts: list[str] = []
    star = False  # a `*` or `*args` is already in scope, so `*` must not repeat
    for i, (p, kind) in enumerate(zip(params, kinds)):
        if kind != "positional_only" and i and kinds[i - 1] == "positional_only":
            parts.append("/")
        if kind == "var_positional":
            parts.append("*" + _param(p, bare=True))
            star = True
        elif kind == "var_keyword":
            parts.append("**" + _param(p, bare=True))
        elif kind == "keyword_only":
            if not star:
                parts.append("*")
                star = True
            parts.append(_param(p))
        else:
            parts.append(_param(p))
    if kinds and kinds[-1] == "positional_only":
        parts.append("/")
    sig = f"{obj.name}({', '.join(parts)})"
    if obj.returns is not None:
        sig += f" -> {obj.returns}"
    return sig


def _decorator_names(obj) -> list[str]:
    names = []
    for d in getattr(obj, "decorators", []) or []:
        path = getattr(d, "callable_path", None)
        names.append(str(path) if path else str(getattr(d, "value", d)))
    return names


def _rel(filepath, root: Path) -> str | None:
    if filepath is None:
        return None
    try:
        return str(Path(filepath).resolve().relative_to(root.resolve()))
    except ValueError:
        return str(filepath)
