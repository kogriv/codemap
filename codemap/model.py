"""Neutral code-graph model (DESIGN §2).

Language-neutral core: a node is ``kind + attrs``; edges are typed. Python-isms
live in ``extras`` provided by the extractor, never baked into the core. The JSON
form (DESIGN §2.2) is the canonical store: deterministic (sorted, no timestamps)
so it diffs cleanly.
"""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any

# Bump on any change to the JSON schema (invariant, like bquant's CACHE_SCHEMA_VERSION).
# 0.2: M1.5 — inherits / decorated_by edges; attribute annotations, is_dataclass and
#      dynamic-registration keys in node extras (closes gap-doc CM-01/02/06/07/08).
# 0.3: M4 — best-effort `calls` edges (resolution-labeled); per-function extras
#      `calls` coverage, `control` skeleton, structured `params`/`returns` for
#      type-flow (partially closes CM-03/09/10/11/12).
# 0.4: M6 — repo scope / impact (multi-root). Nodes carry provenance
#      (`extras.root`: core | tests | examples | research | scripts | docs);
#      `doc` node kind + `references` edge (consumer/doc → core symbol) let
#      blast-radius reach beyond the package (closes gap-doc F1).
# 0.5: M7 — registry-aware call bridging. `calls` edges gain resolution
#      `registry` (literal key → exact impl) and `registry-candidate` (factory/
#      getter → all family impls, honest over-approximation) so the call chain
#      reconnects at factory/registry dispatch seams (closes gap-doc F5).
# 0.6: M9 — registry-family Protocol links. `implements` edge (concrete impl →
#      the Protocol it structurally satisfies, matched via the registry family)
#      makes the family queryable and diagrammable though it's never inherited
#      (closes gap-doc F4).
# 0.7: M11 — call-site argument contract. `calls` edges carry `callsites`
#      (how many call expressions collapsed into this edge) and the observed
#      argument shape (`posargs` / `kwargs` / `splat`) so signature-change
#      reasoning is possible (closes gap-doc F7).
# 0.8: M12 — string-key dataflow. `column` node per string subscript key
#      (`column:macd_hist`) with `writes`/`reads` edges (function → column) so
#      "who produces/consumes this DataFrame column" is queryable (closes
#      gap-doc F6). Over-set of columns (dict keys land here too — honest).
# 0.9: M14 — dataflow access-form (soundness/F15). `column` node carries
#      `extras.subscripted` (bool — key was ever accessed as `x['k']`, not only a
#      dict-literal payload key); `reads`/`writes` edges carry `extras.access`
#      (`subscript` | `dict-literal`). B1 dogfood found 71% of column nodes were
#      dict-literal-only payload keys (result dicts, config, rcParams) — the
#      `subscripted` flag lets aggregates surface the ~29% real column-like set
#      while per-key queries and the F6 producer edge stay intact.
# 0.10: R1-C4 — per-function complexity metrics. `extras.complexity` on function
#      nodes carries `cc` (McCabe cyclomatic), `volume` (Halstead), `sloc` (physical
#      span) and `mi` (Maintainability Index, 0–100). Computed in the behavioral AST
#      pass (source-only, stdlib-only, deterministic); Query.hotspots blends them with
#      structural coupling so "complex by McCabe" ranks alongside "big by connectivity".
# 0.11: R1-C20 — attribute-access edges. `accesses` edge (function → the `attribute`
#      node it reads/writes), `extras.access` (`read` | `write`) + `extras.resolution`
#      (`self` | `class` | `construct` | `deep`). Emitted by the `extract/attrflow.py`
#      pass (fast `ast` for self./ClassName./construction-kwargs, deep `jedi` for typed
#      `obj.field`). Wired into impact/references_to so a field's blast-radius is real;
#      an attribute with no modelled accessor reports risk `unknown` (lower bound), never
#      `none` (closes the issue #1 honesty gap — see gaps/attribute_impact_gap_2026-08-22).
# 0.12: R1-C25 — build provenance. New top-level ``provenance`` block: tool identity
#       (name/version/commit — commit absent, never guessed, when installed from a
#       wheel), ``tier`` (fast|deep), input ``scope_id`` (M19.A) and the source vcs
#       commit + dirty flag. **Timestamp-free and path-free by construction** — the
#       clock and the absolute `cwd` stay in the `*.meta.json` sidecar, so the graph
#       remains byte-identical across two builds of a frozen tree and safe to publish.
#       ``codemap_schema`` is now *read* on load: a mismatch raises a diagnostic instead
#       of being silently accepted (gaps/graph_provenance_2026-08-25 — the same tree
#       built four commits apart gave 30 vs 38 edges under one declared schema).
# 0.13: R1-C31 — one path origin per graph, and consumer symbols have a file (issue #12).
#       Every ``file`` in a repo-scoped graph is relative to the **nearest common ancestor
#       of the roots' parents**, not to each root's own parent: with roots in different
#       directories (`src/pkg` beside `tests/`, or both under `research/`) a single graph
#       used to carry two coordinate systems and say so nowhere, so a printed path looked
#       repo-relative when it was not. ``provenance.roots`` records each root relative to
#       that origin rather than by basename — still no absolute path (D5); the origin
#       itself is a machine location and stays in the ``*.meta.json`` sidecar as
#       ``roots_base``. Function/class nodes under a consumer root now carry ``file``
#       (they had ``lineno`` alone, so `search` answered a line number with no file).
SCHEMA_VERSION = "0.13"

# R1-C63: the *answer* has a shape too, and consumers diff it. `SCHEMA_VERSION` versions the
# artifact; 0.0.20 left the graph byte-identical and changed the architecture report and the
# gate's lines completely (a cycle answer became a tangle), which on a text diff is
# indistinguishable from the #20 defect — where the text moved between runs of one version,
# without anyone deciding it. The only thing that told the consumer apart was a message I
# wrote by hand.
#
# Bump on a change to the **structure a consumer sees**: a block appears or vanishes, a
# counted unit changes meaning, a verdict or heading changes shape, a field in a structured
# answer changes type or semantics. Do **not** bump for wording, typos or added prose inside
# an existing note — a version that ticks on whitespace stops being read, which is worse than
# not having one. Independent of SCHEMA_VERSION by design: the graph can be identical while
# this moves, and that is the case it exists for.
#
# Starts at 1 with 0.0.21 and makes no claim about earlier releases: the answer format changed
# many times before it, and numbering that retroactively would be inventing a history.
#
# History:
#   1 — 0.0.21: first numbered format.
#   2 — pack honesty: `pack` carries `seeds`, `unreachable_from_seeds` and `coverage`
#       blocks, and a seed set that resolves to nothing is a refusal instead of the
#       global pack (docs/design/pack_honesty.md). Before 2 was released, a seeded
#       pack also began walking both ways by default — what the seeds use and what
#       uses them — with `coverage.walk` naming the walk (R1-C66,
#       docs/design/pack_direction.md). Not a separate number: no release ever
#       answered 2 without it.
#   3 — the gate's verdict changed shape twice: an `[architecture]` section that departs from
#       the schema is refused ("Contract not read — nothing was enforced", exit 2) where it was
#       read as absent or partly enforced (R1-C69, docs/design/contract_validation.md); and
#       `check --graph` carries a currency line, and its structured answer a `graph_currency`
#       block, with a graph behind its source tree failing the gate (R1-C70,
#       docs/design/check_graph_currency.md).
#   4 — `report behavior` states the whole and its parts: call sites in function bodies,
#       nested functions, module-level code and class bodies, plus sites in shadowed
#       bodies that are not walked; the structured answer gains `by_scope` and
#       `shadowed_not_walked` (R1-C74, docs/design/call_site_conservation.md).
#   5 — `tests` names the band after the nearest (`next_band`, a "… N more test(s) at distance d"
#       line) and says the nearest band closed the answer instead of "searched N hop(s) back";
#       `--all-bands` lists every band, each row carrying its distance and confidence; a helper
#       function inside a collected test module costs no hop in `tests` and `covers`, so
#       distances move where one sits on the path (R1-C80, docs/design/tests_through_helpers.md).
#   6 — `review` reads changed lines, not whole hunks; a module's dossier counts direct references
#       to the module (its importers), not every reference into every member, and has no call-site
#       contract; module constants gain `accesses` readers (R1-C82, docs/design/review_changed_lines.md).
#   7 — `tests` row confidence is route-aware: a test reached only through a dispatch
#       over-approximation (registry or Protocol fan-out) is `low`, and the caveat says so;
#       Protocol implementers are linked structurally and consumer-root calls on typed receivers
#       resolve (R1-C81, docs/design/protocol_dispatch.md).
#   8 — `review` places diff paths by a unique suffix when they do not match exactly, and reports
#       `mapped_paths`, `unplaced_files`, `skipped_files`; `unresolved_hunks` keeps only lines in
#       placed files; nothing placed is exit 2 (R1-C87, docs/design/review_path_base.md).
#   9 — every serve/MCP envelope carries `currency` (the served graph against the tree now,
#       cached `--currency-ttl` seconds, `checked_seconds_ago`); `stats` shows it beside
#       `freshness` (R1-C85, docs/design/mcp_graph_currency.md); `review` names the doc pages a
#       diff changes (`changed_docs`, R1-C89, docs/design/review_docs.md).
#  10 — `currency` says how it was checked (`via`: `recipe` or the graph's provenance roots,
#       R1-C90), so a graph built elsewhere is `current`/`behind` where it was `unknown`; repo-scoped
#       `build --incremental` is applied (R1-C86).
#  11 — a not-found resolution whose input names a source file codemap does not read (`.ts`,
#       `.go`, …) carries `outside_graph: {language, advise}`; new op `advise` (R1-C110,
#       docs/design/advise.md).
#  12 — `report dead-code` (JSON) carries `called_only_from_outside` and `uncalled_public`; a bound method
#       handed on as a value is a `references` edge with resolution `self` (R1-C118). `check` (JSON) carries
#       `known_stale` when a known-cycles list is declared (R1-C116).
#  13 — versioned MCP output, outcome and error fields, strict check, verified source,
#       full/limited result metadata, and hotspot totals (R1-C137…C146).
ANSWER_FORMAT = 13

# Closed vocabulary of edge types (R1-C7). Node ``kind`` is deliberately an OPEN set
# (DESIGN §2 — new entity kinds may appear), but edges are TYPED: every relationship
# codemap emits is one of these, each with a fixed meaning. This is the machine-
# checkable contract — a new relationship must be added here (and documented) rather
# than emitted silently; ``tests/test_r1c7_edge_vocab.py`` fails if a graph carries a
# type not in this set (or if a declared type stops appearing on the dogfood target).
EDGE_TYPES = frozenset({
    "contains",       # parent → member (module→class/func, class→method)
    "imports",        # module → module it imports (internal, resolved to canonical)
    "export",         # package → symbol it re-exports (extras.public marks __all__)
    "inherits",       # class → base class (extras.external for out-of-package bases)
    "decorated_by",   # symbol → the decorator applied to it
    "calls",          # caller function → callee (extras.resolution: how it resolved)
    "references",     # consumer/doc/dispatch site → the core symbol it names
    "implements",     # concrete class → the Protocol it structurally satisfies (M9)
    "reads",          # function → string-keyed column it reads (extras.access)
    "writes",         # function → string-keyed column it writes (extras.access)
    "accesses",       # function → attribute node it reads/writes (extras.access, R1-C20)
})

# Routes emitted by the core behavioral pass. Incremental builds carry these
# calls forward from unaffected modules, and repeated samples merge their variants.
BEHAVIOR_CALL_RES = frozenset({"module", "self", "imported", "deep", "annotated-field", "literal-getattr"})

# Closed vocabulary of ``extras.resolution`` (R1-C39), keyed by (edge type, value).
#
# The route was already on the edge before this table existed — `calls` alone carries six
# distinguishable values — but five modules emitted them and nothing enumerated them, so a
# new or mistyped value shipped in silence. The guard is the R1-C7 shape: a pair absent
# here fails, and a row that stops appearing in any build fails too.
#
# ``means`` is the honest part. On `calls`/`accesses` the value says **how the target was
# found** (route); on `references` three of four values say **what kind of site** it was
# (an annotation, a name used as a value, a doc mention) and only `imported` is a route.
# One field, two questions — stated rather than papered over (design D4).
#
# ``confidence`` is a *grade*, never a probability: `exact` (the target came from a binding
# read in the source), `inferred` (a receiver type came from Jedi or an annotation),
# `heuristic` (a name
# match, not a binding — an honest over-approximation). A computed float would read as a
# precision that is not there. It is derived, never stored: writing it on the edge would be
# a second source of truth for a pure function of the first (design D2/D3).
RESOLUTIONS: dict[tuple[str, str], dict[str, str]] = {
    ("calls", "self"): {"means": "route", "confidence": "exact",
                        "how": "receiver is `self`; target is a member of the enclosing class"},
    ("calls", "module"): {"means": "route", "confidence": "exact",
                          "how": "the name is defined at this module's level"},
    ("calls", "imported"): {"means": "route", "confidence": "exact",
                            "how": "the name is bound by an import statement in this file"},
    ("calls", "deep"): {"means": "route", "confidence": "inferred",
                        "how": "receiver type inferred by jedi (deep tier only)"},
    ("calls", "annotated-field"): {"means": "route", "confidence": "inferred",
                                   "how": "receiver field assigned from an annotated constructor parameter"},
    ("calls", "literal-getattr"): {"means": "route", "confidence": "inferred",
                                   "how": "a builtin getattr with a literal member on a locally proven instance"},
    ("calls", "registry"): {"means": "route", "confidence": "exact",
                            "how": "a literal registry key resolved to the registered impl (M7)"},
    ("calls", "registry-candidate"): {
        "means": "route", "confidence": "heuristic",
        "how": "a factory/getter call fanned out to every member of the family — an "
               "honest over-approximation, not a resolved target"},
    ("calls", "protocol"): {
        "means": "route", "confidence": "heuristic",
        "how": "a call on a Protocol method fanned out to every structural implementer — "
               "the receiver is one of them, which one is not known (R1-C81)"},
    ("calls", "named-dispatch"): {
        "means": "route", "confidence": "heuristic",
        "how": "literal key matched to a function registered on the same source-bound "
               "registry instance (R1-C107)"},
    ("calls", "local"): {"means": "route", "confidence": "exact",
                         "how": "a consumer-root call to a def at the level of the same module "
                                "(R1-C80); the consumer-root form of `module`"},
    ("calls", "typed"): {"means": "route", "confidence": "exact",
                         "how": "a consumer-root call on an expression typed by a constructor "
                                "or a return annotation (R1-C81)"},
    ("accesses", "self"): {"means": "route", "confidence": "exact",
                           "how": "`self.attr` inside the class that declares the attribute"},
    ("accesses", "class"): {"means": "route", "confidence": "exact",
                            "how": "`Class.attr` through an import or module member"},
    ("accesses", "construct"): {"means": "route", "confidence": "exact",
                                "how": "`Class(...).attr` — the constructor names the owner"},
    ("accesses", "deep"): {"means": "route", "confidence": "inferred",
                           "how": "owner type inferred by jedi (deep tier only)"},
    ("accesses", "name"): {"means": "route", "confidence": "exact",
                           "how": "a module attribute read by bare name — through an import "
                                  "or in its own module; a local binding shadows it (R1-C82)"},
    ("references", "annotation"): {"means": "site", "confidence": "exact",
                                   "how": "the symbol appears in a type annotation"},
    ("references", "name"): {"means": "site", "confidence": "exact",
                             "how": "the symbol is named as a value (dict entry, default=…)"},
    ("references", "dispatch"): {"means": "site", "confidence": "heuristic",
                                 "how": "loaded by name: `import_module(\"pkg.sub.\" + x)` and `getattr(m, \"run\")` "
                                        "in one scope reach every `pkg.sub.<mod>.run` (R1-C120)"},
    ("references", "self"): {"means": "site", "confidence": "exact",
                             "how": "a bound method `self.m` / `cls.m` handed on as a value, not called "
                                    "(a callback, `prepare=self.m`) (R1-C118)"},
    ("references", "doc"): {"means": "site", "confidence": "exact",
                            "how": "a documentation file names the symbol"},
    ("references", "local"): {"means": "route", "confidence": "exact",
                              "how": "a consumer root names a def at the level of the same module "
                                     "without calling it (R1-C80)"},
    ("references", "imported"): {"means": "route", "confidence": "exact",
                                 "how": "a consumer root names an imported core symbol"},
    ("reads", "string-key"): {"means": "route", "confidence": "exact",
                              "how": "a literal subscript key — the column set is an "
                                     "over-set, dict access lands here too"},
    ("writes", "string-key"): {"means": "route", "confidence": "exact",
                               "how": "a literal subscript key (see `reads`)"},
    ("imports", "flat"): {"means": "route", "confidence": "exact",
                          "how": "sibling import under a flat layout (R1-C21)"},
    ("export", "flat"): {"means": "route", "confidence": "exact",
                         "how": "re-export inferred under a flat layout (R1-C21)"},
}

#: Edge types that carry no ``resolution``: pure syntax, with no route to record.
UNRESOLVED_EDGE_TYPES = frozenset({"contains", "inherits", "decorated_by", "implements"})

#: Grades, strongest first — the order `min_confidence` filters by.
CONFIDENCE_ORDER = ("exact", "inferred", "heuristic")

#: A value this build's table does not know. Reachable only from an artifact built by
#: another version of the tool — never from a graph this build produced (the guard test
#: is what keeps that true), so it is reported, not raised, when a graph is merely read.
UNKNOWN_CONFIDENCE = "unknown"


def resolution_of(edge, *, strict: bool = True) -> dict[str, str] | None:
    """The table row for ``edge``, or ``None`` when it carries no ``resolution``.

    ``None`` is a legitimate answer (``contains`` has no route), and it is distinct from
    a value the table does not know. Under ``strict`` that one raises — a silent unknown
    is how an open vocabulary pretends to be closed — and this is the form the guard test
    uses; the builders check a whole graph with :func:`check_routes` (R1-C91). Reading a *foreign* graph passes ``strict=False`` and gets an
    ``unknown`` grade instead: refusing to open an artifact from another version is a
    worse answer than saying which part of it this build cannot grade.
    """
    value = edge.extras.get("resolution")
    if value is None:
        return None
    row = RESOLUTIONS.get((edge.type, value))
    if row is None:
        if not strict:
            return {"means": "route", "confidence": UNKNOWN_CONFIDENCE,
                    "how": f"{value!r} is not in this build's table"}
        raise KeyError(f"unknown resolution {value!r} on a {edge.type!r} edge — add it to "
                       f"RESOLUTIONS (codemap/model.py) with its meaning and grade")
    return row


def confidence_of(edge, *, strict: bool = True) -> str | None:
    """Grade of ``edge``: exact | inferred | heuristic, or ``None`` when it has no route."""
    row = resolution_of(edge, strict=strict)
    return row["confidence"] if row else None


def unrecognised_routes(graph) -> dict[str, int]:
    """``{"type:resolution": edges}`` for every pair this build's table does not know (R1-C91)."""
    out: dict[str, int] = {}
    for e in graph.edges:
        value = e.extras.get("resolution")
        if value is not None and (e.type, value) not in RESOLUTIONS:
            key = f"{e.type}:{value}"
            out[key] = out.get(key, 0) + 1
    return dict(sorted(out.items()))


def check_routes(graph) -> None:
    """Refuse a graph this build produced with a route its own table does not grade (R1-C91 D2).

    Called by every builder, so every build in the suite guards the table — not a fixture
    list someone has to remember to extend. That list missed R1-C80's `local` for six
    releases, and every repo graph carried 1107 edges graded `unknown` on one tree.
    """
    unknown = unrecognised_routes(graph)
    if unknown:
        raise KeyError(f"this build emitted route(s) its table does not know: {unknown} — add "
                       "them to RESOLUTIONS (codemap/model.py) with their meaning and grade")


# The subset of EDGE_TYPES an incremental build splices from the old graph for modules
# it did not recompute (``incremental.py``) — and therefore the classes a deep+incremental
# graph answers from an *earlier* build's jedi sample (R1-C43). Lives with the vocabulary
# because two layers that may not import each other need it: the extractor's union
# (R1-C45) and the serve layer, which derives from it which ops must say so (R1-C44 / D4).
SPLICED_EDGE_TYPES = frozenset({"calls", "accesses", "references"})


@dataclass
class Node:
    """A code entity. ``id`` is its canonical definition path (DESIGN §2.1)."""

    id: str
    kind: str  # module | class | function | attribute | doc | column (open set — DESIGN §2)
    file: str | None = None
    lineno: int | None = None
    endlineno: int | None = None
    signature: str | None = None
    docstring: str | None = None
    visibility: str = "public"  # public | private
    decorators: list[str] = field(default_factory=list)
    is_deprecated: bool = False
    extras: dict[str, Any] = field(default_factory=dict)


@dataclass
class Edge:
    """A typed relationship between two nodes (by id)."""

    type: str  # one of EDGE_TYPES (closed vocabulary, R1-C7): contains | imports |
    #            export | inherits | decorated_by | calls | references | implements |
    #            reads | writes | accesses  (§2)
    source: str
    target: str
    extras: dict[str, Any] = field(default_factory=dict)


@dataclass
class Graph:
    """The code graph: nodes + edges over a single target package."""

    target: str
    nodes: dict[str, Node] = field(default_factory=dict)
    edges: list[Edge] = field(default_factory=list)
    #: R1-C25 — what produced this graph (see ``codemap/provenance.py``). Serialized.
    provenance: dict[str, Any] = field(default_factory=dict)
    #: The ``codemap_schema`` this graph was *loaded* from, or None for a fresh build.
    #: Not serialized and not part of equality — it describes the file, not the graph.
    loaded_schema: str | None = field(default=None, compare=False, repr=False)

    def add_node(self, node: Node) -> None:
        self.nodes[node.id] = node

    def add_edge(self, edge: Edge) -> None:
        self.edges.append(edge)

    # -- canonical serialization (deterministic — DESIGN §2.2) --------------

    def to_dict(self) -> dict[str, Any]:
        import json as _json
        nodes = [asdict(self.nodes[nid]) for nid in sorted(self.nodes)]
        # Sort by the full edge content, not just (type, source, target): two edges
        # can share that triple but differ in `extras` (e.g. a behavioral `calls` and
        # a registry-dispatch `calls`). Including a stable render of `extras` in the
        # key makes the order **insertion-independent**, so an incremental rebuild
        # (R1-C9), which splices edges in a different order, serializes identically to
        # a full build.
        edges = sorted(
            (asdict(e) for e in self.edges),
            key=lambda e: (e["type"], e["source"], e["target"],
                           _json.dumps(e["extras"], sort_keys=True, ensure_ascii=False)),
        )
        return {
            "codemap_schema": SCHEMA_VERSION,
            "target": self.target,
            # R1-C25: always emitted, even empty — a stable shape diffs cleanly, and an
            # empty block is itself the honest statement "this build recorded nothing".
            "provenance": self.provenance,
            "nodes": nodes,
            "edges": edges,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Graph":
        """Build a graph from its JSON form, refusing one whose structure is not a graph's (R1-C125).

        A graph file is an artifact anyone can hand over, and some of its fields reach the filesystem (`source`
        reads ``node.file``, the vault writes per node). Checked here: the field types, and that every ``file`` is
        a relative path that stays below its root. Edge types and node kinds outside this build's vocabulary are
        **not** refused — a graph from a newer codemap degrades instead (R1-C37).
        """
        validate_graph_dict(data)
        g = cls(target=data["target"])
        g.provenance = data.get("provenance") or {}
        # Read the schema the file declares (R1-C25/D3). It used to be written and never
        # read, so a graph predating an extraction change was consumed without a word.
        # "" (not None) when the file declared nothing: None must keep meaning
        # "this graph was never loaded from a file", so a fresh build stays quiet.
        g.loaded_schema = data.get("codemap_schema", "")
        for n in data["nodes"]:
            g.add_node(Node(**n))
        for e in data["edges"]:
            g.add_edge(Edge(**e))
        return g


class GraphFormatError(ValueError):
    """A graph file whose structure is not a codemap graph's (R1-C125); the message names the field."""


_NODE_FIELDS = {"id", "kind", "file", "lineno", "endlineno", "signature", "docstring", "visibility",
                "decorators", "is_deprecated", "extras"}
_EDGE_FIELDS = {"type", "source", "target", "extras"}


def safe_relative_file(value: str) -> bool:
    """A node's ``file``: relative, POSIX, no `..` — what every extractor writes (provenance D5)."""
    import re as _re
    return bool(value) and not value.startswith(("/", "\\")) and not _re.match(r"^[A-Za-z]:", value) \
        and ".." not in value.replace("\\", "/").split("/")


def validate_graph_dict(data) -> None:
    def bad(where: str, why: str):
        raise GraphFormatError(f"not a codemap graph: {where} {why}")
    if not isinstance(data, dict):
        bad("the document", f"is a {type(data).__name__}, not an object")
    if not isinstance(data.get("target"), str):
        bad("`target`", "must be a string")
    if data.get("provenance") is not None and not isinstance(data["provenance"], dict):
        bad("`provenance`", "must be an object")
    for key in ("nodes", "edges"):
        if not isinstance(data.get(key), list):
            bad(f"`{key}`", "must be a list")
    for i, n in enumerate(data["nodes"]):
        w = f"nodes[{i}]"
        if not isinstance(n, dict):
            bad(w, "must be an object")
        extra = set(n) - _NODE_FIELDS
        if extra:
            bad(w, f"has unknown field(s) {sorted(extra)}")
        for f in ("id", "kind"):
            if not isinstance(n.get(f), str) or not n.get(f):
                bad(f"{w}.{f}", "must be a non-empty string")
        f = n.get("file")
        if f is not None and (not isinstance(f, str) or not safe_relative_file(f)):
            bad(f"{w}.file", f"= {f!r} must be a relative path without `..`")
        for f in ("lineno", "endlineno"):
            v = n.get(f)
            if v is not None and (isinstance(v, bool) or not isinstance(v, int) or v < 0):
                bad(f"{w}.{f}", f"= {v!r} must be a non-negative integer")
        for f in ("signature", "docstring", "visibility"):
            if n.get(f) is not None and not isinstance(n[f], str):
                bad(f"{w}.{f}", "must be a string")
        if "decorators" in n and not (isinstance(n["decorators"], list)
                                      and all(isinstance(x, str) for x in n["decorators"])):
            bad(f"{w}.decorators", "must be a list of strings")
        if "extras" in n and not isinstance(n["extras"], dict):
            bad(f"{w}.extras", "must be an object")
    for i, e in enumerate(data["edges"]):
        w = f"edges[{i}]"
        if not isinstance(e, dict):
            bad(w, "must be an object")
        extra = set(e) - _EDGE_FIELDS
        if extra:
            bad(w, f"has unknown field(s) {sorted(extra)}")
        for f in ("type", "source", "target"):
            if not isinstance(e.get(f), str) or not e.get(f):
                bad(f"{w}.{f}", "must be a non-empty string")
        if "extras" in e and not isinstance(e["extras"], dict):
            bad(f"{w}.extras", "must be an object")
