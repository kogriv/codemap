"""Griffe object → its source file, normalized (R1-C21 / design D4).

``filepath`` on a griffe object has **three** shapes, not two:

- a ``Path`` — the ordinary module/class/function case;
- ``None`` — no file (synthetic objects);
- a ``list[Path]`` — a **namespace package** (a directory with no ``__init__.py``),
  which has search locations rather than one source file.

Every consumer used to take the first two into account and crash on the third
(``TypeError: ... not 'list'``, issue #4). The list shape is normalized here, once,
so no pass has to know about it: a namespace package has no single file, and ``None``
is the value every one of those call sites already handles.

Note the shape that made the old guards fail: ``if not fp`` *passes* a non-empty
list, so each site sailed past its own check straight into ``Path(list)``.
"""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass
from pathlib import Path

_LEXICAL_SCOPES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda,
                   ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)


def _scope_nodes(body):
    for node in body:
        yield node
        if isinstance(node, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
            # Comprehension iteration targets are local, but walrus targets escape.
            yield from (n.target for n in ast.walk(node) if isinstance(n, ast.NamedExpr))
        elif not isinstance(node, _LEXICAL_SCOPES):
            yield from _scope_nodes(ast.iter_child_nodes(node))


def _bound_names(node):
    match node:
        case ast.Name(id=name, ctx=ast.Store() | ast.Del()) | ast.arg(arg=name):
            return (name,)
        case ast.FunctionDef(name=name) | ast.AsyncFunctionDef(name=name) | ast.ClassDef(name=name):
            return (name,)
        case ast.Import(names=names):
            return tuple(a.asname or a.name.split(".")[0] for a in names)
        case ast.ImportFrom(names=names):
            return tuple(a.asname or a.name for a in names)
        case ast.Global(names=names) | ast.Nonlocal(names=names):
            return names
        case ast.ExceptHandler(name=name) | ast.MatchAs(name=name) | ast.MatchStar(name=name) | ast.MatchMapping(rest=name):
            return (name,) if name else ()
    return ()


#: A file worth re-parsing for imports griffe's module-level map does not carry: an
#: **indented** import (nested in a function or a class body) or a star import. A
#: module-level import is never indented, so the ordinary file — imports at the top and
#: nowhere else — is skipped without a parse. Shared so the two passes that need those
#: imports (the import graph in `griffe_extractor`, call resolution in `behavior`) gate
#: on one rule instead of two that can drift apart.
NESTED_IMPORT_HINT = re.compile(r"^[ \t]+(?:from|import)\s|import\s+\*", re.MULTILINE)

#: R1-C68 (design ``dotted_imports.md`` D3): a top-level ``import`` statement naming a dotted
#: module. griffe files ``import a.b.c`` under its bound name ``a``, so the import graph has to
#: read the source for it — but only the import graph: call resolution keeps the gate above,
#: since ``a`` *is* the name bound. A false positive (``import a.b as x``) costs one parse.
#: Not seen: a dotted name after a backslash continuation line.
DOTTED_IMPORT_HINT = re.compile(r"^import\s[^\n#]*\w\.\w", re.MULTILINE)


def module_file(obj) -> Path | None:
    """The single source file behind a griffe object, or ``None`` if it has none.

    Only ``.py``/``.pyi`` count as source (R1-C96 / design D2): a compiled module handed
    over by griffe is not read as text by any layer, whatever griffe chose.
    """
    fp = getattr(obj, "filepath", None)
    if fp is None or isinstance(fp, list):
        return None
    fp = Path(fp)
    return fp if fp.suffix in (".py", ".pyi") else None


def is_namespace_dir(obj) -> bool:
    """True for a namespace package (a directory without ``__init__.py``)."""
    return isinstance(getattr(obj, "filepath", None), list)


def module_identity(obj) -> str | None:
    """The **real** path behind a module — symlinks resolved (R1-C23 / design D1).

    A directory symlink that points into its own ancestry makes the same file reachable
    under unboundedly many module names: a single ``loop -> .`` link turned a 17-file
    package into **615 modules** nested 40 deep, silently. Resolving to a canonical path
    lets the walk notice it has read this file already.

    A namespace package has search locations rather than a file; its first location
    identifies it well enough for that purpose.
    """
    fp = getattr(obj, "filepath", None)
    if isinstance(fp, list):
        fp = fp[0] if fp else None
    if fp is None:
        return None
    try:
        return str(Path(fp).resolve())
    except OSError:
        return None


def module_imports(mod, modpath: str, known_modules, *, tree=None) -> dict[str, str]:
    """``mod.imports``, with flat-layout sibling targets package-qualified (R1-C21).

    griffe records an import target exactly as the source writes it, so in a flat layout
    (`from alpha import X`, the directory itself on ``sys.path``) the target is
    ``alpha.X`` — unprefixed, and therefore indistinguishable from ``pandas.X`` to every
    consumer that tests ``target.startswith(pkg + ".")``. Qualifying the map here means
    the inference lives in **one** place and each pass (calls, attribute access) simply
    stops being blind to the layout, rather than each re-deriving it.

    Same guard as the ``imports``-edge resolution (design D2): only a target that is not
    already package-internal, and only when its head names a module sitting **beside**
    the importer. The module-level inference stays visible on the corresponding
    ``imports`` edge, which carries ``extras.resolution="flat"``.
    """
    original = dict(getattr(mod, "imports", None) or {})
    imports = {name: qualify_target(target, modpath, known_modules)
               for name, target in original.items()}
    layout = getattr(known_modules, "same_name", None)
    if layout is None:
        return imports
    fp = module_file(mod)
    if fp is None:
        return imports
    if tree is None:
        try:
            tree = ast.parse(mod.source)
        except (OSError, SyntaxError, ValueError):
            return imports
    wildcard_aliases = {}
    for member in mod.members.values():
        if member.is_alias and member.wildcard_imported:
            wildcard_aliases.setdefault(member.alias_lineno, []).append(member)
    for stmt in scope_imports(tree):
        for binding in source_bindings(stmt, modpath, fp.name):
            if not layout.applies(binding):
                continue
            if binding.name == "*":
                _, target, _, candidates = layout.resolve(binding)
                for alias in wildcard_aliases.get(stmt.lineno, ()):
                    if alias.target_path.startswith(binding.module + "."):
                        suffix = alias.target_path[len(binding.module):]
                        imports[alias.name] = LayoutBinding(target + suffix if target else "")
                # griffe cannot always expand a star import through a namespace.
                # Guard names that either source module can supply in that case.
                for candidate in candidates:
                    exported = layout.source_modules.get(candidate)
                    if exported is not None:
                        for member in exported.members.values():
                            if member.is_wildcard_exposed and member.name not in mod.members:
                                imports.setdefault(member.name, LayoutBinding(""))
                continue
            # Keep griffe's choice of binding when a different target shadows it.
            if original.get(binding.head) == binding.griffe_target:
                bind_import(imports, binding, layout)
    return imports


@dataclass(frozen=True)
class SourceImport:
    module: str
    member: str
    name: str
    relative: bool

    @property
    def target(self):
        return f"{self.module}.{self.member}" if self.member else self.module

    @property
    def head(self):
        return self.name.split(".", 1)[0]

    @property
    def griffe_target(self):
        return self.head if "." in self.name else self.target


def source_bindings(stmt, modpath: str, filename: str):
    """Keep the module operand and member suffix of an import separate."""
    if isinstance(stmt, ast.Import):
        for alias in stmt.names:
            yield SourceImport(alias.name, "", alias.asname or alias.name, False)
        return
    base = modpath.split(".") if filename in {"__init__.py", "__init__.pyi"} else (
        modpath.split(".")[:-1])
    anchor = base[:len(base) - stmt.level + 1] if stmt.level else []
    module = ".".join(anchor + ([stmt.module] if stmt.module else []))
    if module:
        for alias in stmt.names:
            yield SourceImport(module, "" if alias.name == "*" else alias.name,
                               alias.asname or alias.name, bool(stmt.level))


def scope_imports(tree):
    """Imports in one lexical scope, including imports inside control statements."""
    for child in ast.iter_child_nodes(tree):
        if isinstance(child, (ast.Import, ast.ImportFrom)):
            yield child
        elif not isinstance(child, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            yield from scope_imports(child)


class SameNameLayout:
    """The two source-backed interpretations of an import under a namespace root."""

    def __init__(self, graph, root: str, modules, aliases=(), source_modules=None):
        self.root = root
        self.inner = f"{root}.{root}"
        self.modules = modules
        self.nodes = graph.nodes
        self.aliases = aliases
        self.source_modules = source_modules or {}

    def applies(self, binding: SourceImport) -> bool:
        return binding.module.split(".", 1)[0] == self.root

    def _candidate(self, module, member, *, package_fallback=False):
        if module not in self.modules:
            return None
        target = f"{module}.{member}" if member else module
        if target in self.modules and target != self.root:
            return target, target
        if member and (target in self.nodes or target in self.aliases):
            return module, target
        source = self.nodes[module].file
        if source and member and (package_fallback or Path(source).stem != "__init__"):
            # A source module can supply a member dynamically. Prefer a known
            # member or submodule over a package that could supply it dynamically.
            return module, target
        return None

    def resolve(self, binding: SourceImport):
        """Return (dependency, target, inferred, competing graph ids)."""
        exact = self._candidate(binding.module, binding.member)
        if binding.relative:
            # The relative anchor is itself evidence, including a namespace anchor.
            dependency, target = exact or (binding.module, binding.target)
            return dependency, target, False, ()
        shifted_module = f"{self.root}.{binding.module}"
        shifted = self._candidate(shifted_module, binding.member)
        if exact is None and shifted is None and binding.member:
            exact = self._candidate(binding.module, binding.member, package_fallback=True)
            shifted = self._candidate(shifted_module, binding.member, package_fallback=True)
        if exact and shifted:
            candidates = tuple(sorted(target if target in self.nodes else module
                                      for module, target in (exact, shifted)))
            return None, "", False, candidates
        if exact or shifted:
            dependency, target = exact or shifted
            return dependency, target, shifted is not None, ()
        return None, "", False, ()

    def jedi_target(self, name, filepath):
        """Distinguish two definition IDs using Jedi's source location."""
        shifted = f"{self.root}.{name}"
        if name not in self.nodes or shifted not in self.nodes:
            return name
        if filepath is not None:
            for candidate in (name, shifted):
                module = deepest_module(candidate, self.root, self.modules)
                source = module_file(self.source_modules.get(module))
                if source is not None and source.resolve() == Path(filepath).resolve():
                    return candidate
        return None


class LayoutBinding(str):
    """A source-checked target, empty when the binding has no supported resolution."""


def bind_import(imports, binding, layout):
    _, target, _, _ = layout.resolve(binding)
    if binding.name != binding.head:
        # A dotted import proves the qualified prefix. Keep independent dotted
        # bindings even though Python exposes them under the same head.
        if not isinstance(imports.get(binding.head), LayoutBinding):
            imports[binding.head] = LayoutBinding("")
    imports[binding.name] = LayoutBinding(target)


def has_same_name_package(graph, root: str) -> bool:
    """Whether a namespace target wraps a source-backed package of the same name."""
    outer = graph.nodes.get(root)
    inner_id = f"{root}.{root}"
    inner = graph.nodes.get(inner_id)
    if not (outer and outer.kind == "module" and outer.file is None
            and inner and inner.kind == "module"):
        return False
    directory = Path(root, root)
    if inner.file is not None:
        return Path(inner.file) == directory / "__init__.py"
    return any(node.kind == "module" and node.id.startswith(inner_id + ".")
               and node.file and (source := Path(node.file)).suffix == ".py"
               and source.parent.is_relative_to(directory)
               for node in graph.nodes.values())


class KnownModules(frozenset):
    """The module ids the flat inference may resolve to, plus the root anchor (R1-C94 D3).

    ``root_anchor`` is the target package id when the target is a namespace root (no
    ``__init__.py``: the repository-root case, whose directory is on ``sys.path``), else
    None. Then an import whose head names a module directly under the root resolves there
    when no sibling of the importer matches first.
    """

    root_anchor: str | None = None
    same_name: SameNameLayout | None = None

    def __new__(cls, ids=(), root_anchor: str | None = None):
        self = super().__new__(cls, ids)
        self.root_anchor = root_anchor
        return self


def flat_known_modules(graph, core_pkg: str, modules, *, aliases=(), structural=False) -> KnownModules:
    """``known_modules`` for the import map: empty unless the flat inference applies."""
    if not structural and not flat_inference_applies(graph, core_pkg):
        return KnownModules()
    root = graph.nodes.get(core_pkg)
    known = KnownModules(modules, core_pkg if root is not None and root.file is None else None)
    if has_same_name_package(graph, core_pkg):
        # Behavioral callers pass the indexed griffe modules. Structural callers
        # already have the aliases from their walk.
        source_modules = None
        if isinstance(modules, dict):
            aliases = {f"{mid}.{name}" for mid, mod in modules.items()
                       for name, member in mod.members.items() if member.is_alias}
            source_modules = modules
        else:
            aliases = set(aliases)
        known.same_name = SameNameLayout(graph, core_pkg,
                                         {mid for mid in known if mid in graph.nodes},
                                         aliases, source_modules)
    return known


def deepest_module(path: str, stop: str, known_modules) -> str:
    """The longest prefix of ``path`` that is a known module, not shorter than ``stop``."""
    while path != stop and path not in known_modules:
        path = path.rsplit(".", 1)[0]
    return path


def flat_resolve(target: str, modpath: str, known_modules) -> str | None:
    """The module-qualified form of a flat-layout import target, or None (R1-C21, R1-C94).

    Sibling first (D2: the head names a module beside the importer), then — on a namespace
    root only — the root (D3: the head names a module directly under the target). The
    nearer one wins, as ``sys.path[0]`` (the script's own directory) wins at runtime.
    Returns the qualified *path* (``<parent>.<target>``), not truncated to a module.
    """
    if "." not in modpath:
        return None
    head = target.split(".", 1)[0]
    parent = modpath.rsplit(".", 1)[0]
    if f"{parent}.{head}" in known_modules:
        return f"{parent}.{target}"
    anchor = getattr(known_modules, "root_anchor", None)
    if anchor and parent != anchor and f"{anchor}.{head}" in known_modules:
        return f"{anchor}.{target}"
    return None


def qualify_target(target: str, modpath: str, known_modules) -> str:
    """One import target, package-qualified if it names a flat-layout sibling (R1-C21).

    The rule of :func:`module_imports` for a single entry, so the function-local import
    map (R1-C30) reaches the same verdict as the module-level one instead of re-deriving
    the layout inference a third time.
    """
    if "." not in modpath:
        return target
    pkg = modpath.split(".", 1)[0] + "."
    if target.startswith(pkg):
        return target
    return flat_resolve(target, modpath, known_modules) or target


def flat_inference_applies(graph, core_pkg: str) -> bool:
    """Does the flat-layout inference (R1-C21) apply to this core? One predicate, three users.

    True for a namespace root (no file), or when the structural pass emitted at least one
    ``imports`` edge labelled ``resolution="flat"``. Since R1-C72 that pass emits none in a core
    that imports itself by package-qualified or relative name: there a bare ``import warnings``
    is absolute — the standard library — however a module beside the importer is named
    (design ``flat_inference_in_packages.md``). The import map for calls and attribute access
    (``module_imports`` / ``qualify_target``, the deep tier's ``_flat_qualify``) and the
    cross-root gate (``roots.core_is_flat``) all ask this, so they cannot disagree.
    """
    root = graph.nodes.get(core_pkg)
    return (root is not None and root.file is None) or any(
        e.type == "imports" and e.extras.get("resolution") == "flat" for e in graph.edges)
