"""Absolute imports when a namespace target wraps its same-named package."""

import pytest

from codemap import store
from codemap.cli import main
from codemap.extract.griffe_extractor import extract
from codemap.extract.gsource import has_same_name_package
from codemap.incremental import update_graph
from codemap.scope import resolve_scope
from codemap.serve.session import Session


ENGINE = "parcel.parcel.models.engine"
OUTER_ENGINE = "parcel.models.engine"
SHIP = ENGINE + ".ship"


def write(root, path, source=""):
    file = root / path
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(source, encoding="utf-8")
    return file


def fixture(tmp_path):
    root = tmp_path / "parcel"
    write(root, "parcel/__init__.py", "from parcel.models.engine import ship\n")
    write(root, "parcel/models/__init__.py")
    write(root, "parcel/models/engine.py", "def ship(): pass\n")
    write(root, "parcel/sub/__init__.py")
    write(root, "parcel/sub/start.py",
          "from parcel.models.engine import ship\ndef run(): ship()\n")
    write(root, "launch.py", "from parcel.models.engine import ship\ndef run(): ship()\n")
    return root


def edges(graph, kind, source):
    return [edge for edge in graph.edges if edge.type == kind and edge.source == source]


def facts(graph, kind, source):
    return {(edge.target, edge.extras.get("resolution")) for edge in edges(graph, kind, source)}


@pytest.mark.parametrize("deep", [False, True])
def test_exact_destination_and_package_comparator(tmp_path, deep):
    root = fixture(tmp_path)
    marker = tmp_path / "executed"
    write(root, "parcel/models/engine.py",
          f"open({str(marker)!r}, 'w').close()\ndef ship(): pass\n")
    outer = extract(root, deep=deep)
    inner = extract(root / "parcel", deep=deep)
    assert outer.nodes[ENGINE].file == "parcel/parcel/models/engine.py"
    assert outer.nodes["parcel"].file is None
    for source in ("parcel.launch", "parcel.parcel", "parcel.parcel.sub.start"):
        assert facts(outer, "imports", source) == {(ENGINE, "flat")}
        assert facts(outer, "export", source) == {(SHIP, "flat")}
    for source in ("parcel", "parcel.sub.start"):
        assert facts(inner, "imports", source) == {(OUTER_ENGINE, None)}
        assert facts(inner, "export", source) == {(OUTER_ENGINE + ".ship", None)}
    for graph, source, target in (
        (outer, "parcel.launch.run", SHIP),
        (outer, "parcel.parcel.sub.start.run", SHIP),
        (inner, "parcel.sub.start.run", OUTER_ENGINE + ".ship"),
    ):
        assert {e.target for e in edges(graph, "calls", source)} == {target}
    assert "ambiguous_imports" not in outer.provenance["inputs"]
    assert not marker.exists()


@pytest.mark.parametrize("deep", [False, True])
def test_collision_does_not_override_independent_bindings(tmp_path, deep):
    root = fixture(tmp_path)
    write(root, "models/engine.py", "def ship(): pass\n")
    write(root, "parcel/controls.py", """\
from typing import TYPE_CHECKING
from .models.engine import ship as relative
from ..models.engine import ship as outer_relative
from parcel.parcel.models.engine import ship as canonical
from parcel.models.engine import ship as ambiguous
import parcel.models.engine
import parcel.models.engine as engine
import parcel.parcel.models.engine
if TYPE_CHECKING:
    from parcel.models.engine import ship as type_only
def run():
    relative()
    outer_relative()
    canonical()
    ambiguous()
    engine.ship()
    parcel.models.engine.ship()
    parcel.parcel.models.engine.ship()
    callback = ambiguous
def local():
    from parcel.models.engine import ship
    ship()
def local_relative():
    from .models.engine import ship
    ship()
class Body:
    from parcel.models.engine import ship
    ship()
""")
    write(root, "scoped.py", """\
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from parcel.models.engine import ship
def run():
    from parcel.models.engine import ship
    ship()
""")
    write(root, "wildcard.py",
          "from parcel.models.engine import *\ndef run(): ship()\n")
    graph = extract(root, deep=deep)
    source = "parcel.parcel.controls"
    assert {e.extras["as"] for e in edges(graph, "export", source)} == {
        "relative", "outer_relative", "canonical", "parcel"}
    assert facts(graph, "imports", source) == {(ENGINE, None), (OUTER_ENGINE, None)}
    calls = {e.target: e.extras["callsites"] for e in edges(graph, "calls", source + ".run")}
    assert calls == {SHIP: 3, OUTER_ENGINE + ".ship": 1}
    assert not edges(graph, "references", source + ".run")
    assert not edges(graph, "calls", source + ".local")
    assert not edges(graph, "calls", source + ".Body")
    assert facts(graph, "calls", source + ".local_relative") == {(SHIP, "imported")}
    assert not edges(graph, "imports", "parcel.scoped")
    assert not edges(graph, "export", "parcel.scoped")
    assert graph.nodes["parcel.scoped.run"].extras["calls"]["unresolved"] == 1
    assert not edges(graph, "imports", "parcel.wildcard")
    assert not edges(graph, "export", "parcel.wildcard")
    assert not edges(graph, "calls", "parcel.wildcard.run")
    items = graph.provenance["inputs"]["ambiguous_imports"]
    assert items == sorted(items, key=lambda item: (item["source"], item["target"]))
    assert {
        "source": "parcel.launch",
        "target": "parcel.models.engine.ship",
        "candidates": [OUTER_ENGINE + ".ship", SHIP],
    } in items


def test_import_operands_and_other_layouts(tmp_path):
    root = fixture(tmp_path)
    write(root, "parcel/models/__init__.py", "class Widget:\n    thing = 1\n")
    write(root, "invalid.py",
          "from parcel.models.Widget import thing\nimport parcel.models.Widget\n")
    write(root, "parcel/extra/__init__.py",
          "def __getattr__(name): return 1\n")
    write(root, "member.py", "from parcel.extra import runtime_name\n")
    write(root, "submodule.py", "from parcel.models import engine\n")
    write(root, "models/__init__.py")
    write(root, "type_only.py", """\
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from parcel.models.engine import ship
""")
    write(root, "parcel/mixed.py", """\
from parcel.models.engine import ship
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from .models.engine import ship as type_only
""")
    write(root, "missing.py", """\
from parcel.models.Widget import thing
import parcel.models.Widget
from parcel.models import Widget
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from parcel.models.engine import ship
def lazy():
    import parcel.models.engine as engine
    engine.ship()
""")
    graph = extract(root)
    assert not edges(graph, "imports", "parcel.invalid")
    assert not edges(graph, "export", "parcel.invalid")
    assert facts(graph, "imports", "parcel.submodule") == {(ENGINE, "flat")}
    assert facts(graph, "imports", "parcel.member") == {("parcel.parcel.extra", "flat")}
    assert facts(graph, "export", "parcel.member") == {
        ("parcel.parcel.extra.runtime_name", "flat")}
    assert [e.extras for e in edges(graph, "imports", "parcel.type_only")] == [
        {"resolution": "flat", "scope": "type_checking"}]
    assert [e.extras for e in edges(graph, "imports", "parcel.parcel.mixed")] == [
        {"resolution": "flat"}]
    assert {e.target: e.extras for e in edges(graph, "imports", "parcel.missing")} == {
        "parcel.parcel.models": {"resolution": "flat"},
        ENGINE: {"resolution": "flat", "scope": "function"},
    }
    assert {e.extras["as"] for e in edges(graph, "export", "parcel.missing")} == {
        "Widget", "ship"}
    assert facts(graph, "calls", "parcel.missing.lazy") == {(SHIP, "imported")}
    write(root, "__init__.py")
    graph = extract(root)
    assert facts(graph, "imports", "parcel.launch") == {("parcel.models", None)}
    assert facts(graph, "export", "parcel.launch") == {(OUTER_ENGINE + ".ship", None)}
    assert "ambiguous_imports" not in graph.provenance["inputs"]
    other = tmp_path / "other"
    write(other, "parcel/__init__.py")
    write(other, "parcel/models/engine.py", "def ship(): pass\n")
    write(other, "launch.py", "from parcel.models.engine import ship\n")
    graph = extract(other)
    assert facts(graph, "imports", "other.launch") == {("other.parcel.models.engine", "flat")}
    assert "ambiguous_imports" not in graph.provenance["inputs"]
    (root / "__init__.py").unlink()
    (root / "parcel" / "__init__.py").unlink()
    graph = extract(root)
    assert facts(graph, "imports", "parcel.launch") == {(ENGINE, "flat")}


@pytest.mark.parametrize("deep", [False, True])
def test_namespace_inner_and_incremental_collision(tmp_path, deep):
    root = tmp_path / "parcel"
    marker = tmp_path / "setup-ran"
    write(root, "setup.py", f"open({str(marker)!r}, 'w').close()\n")
    write(root, "parcel/models/engine.py", "def ship(): pass\n")
    write(root, "parcel/envs/__init__.py")
    write(root, "parcel/envs/start.py",
          "from parcel.models.engine import ship\ndef run(): ship()\n")
    write(root, "namespace_operand.py", "import parcel.models as models\n")
    write(root, "missing_operand.py",
          "import parcel.models.engine.missing\nfrom parcel.models.missing import ship\n")
    write(root, "canonical.py", "from parcel.parcel.models.engine import ship\n")
    for n in range(12):
        write(root, f"padding_{n}.py")

    source = "parcel.parcel.envs.start"
    graph = extract(root, deep=deep)
    scope = resolve_scope(root, use_git=False)
    assert graph.nodes["parcel.parcel"].file is None
    assert graph.nodes["parcel.parcel.models"].file is None
    assert facts(graph, "imports", "parcel.namespace_operand") == {
        ("parcel.parcel.models", "flat")}
    assert facts(graph, "imports", "parcel.canonical") == {(ENGINE, None)}
    assert not edges(graph, "imports", "parcel.missing_operand")
    assert not edges(graph, "export", "parcel.missing_operand")
    assert facts(graph, "imports", source) == {(ENGINE, "flat")}
    assert facts(graph, "export", source) == {(SHIP, "flat")}
    assert facts(graph, "calls", source + ".run") == {(SHIP, "imported")}
    assert "ambiguous_imports" not in graph.provenance["inputs"]

    for add in (True, False):
        if add:
            collision = write(root, "models/engine.py", "def ship(): pass\n")
        else:
            collision.unlink()
        new_scope = resolve_scope(root, use_git=False)
        graph, info = update_graph(graph, root, scope, new_scope, deep=deep)
        scope = new_scope
        assert info["mode"] == "incremental"
        assert source in info["affected"]
        full = extract(root, deep=deep)
        assert graph.provenance["inputs"] == full.provenance["inputs"]
        for kind, owner, expected in (
            ("imports", source, (ENGINE, "flat")),
            ("export", source, (SHIP, "flat")),
            ("calls", source + ".run", (SHIP, "imported")),
        ):
            assert facts(graph, kind, owner) == facts(full, kind, owner)
            assert facts(graph, kind, owner) == (set() if add else {expected})
        items = graph.provenance["inputs"].get("ambiguous_imports", [])
        assert [item for item in items if item["source"] == source] == ([{
            "source": source, "target": OUTER_ENGINE + ".ship",
            "candidates": [OUTER_ENGINE + ".ship", SHIP],
        }] if add else [])
    assert not marker.exists()


def test_same_name_namespace_requires_source_under_actual_path(tmp_path):
    root = tmp_path / "parcel"
    source = write(tmp_path, "elsewhere/engine.py", "def ship(): pass\n")
    (root / "parcel").mkdir(parents=True)
    (root / "parcel" / "engine.py").symlink_to(source)
    graph = extract(root)
    assert graph.nodes["parcel.parcel"].file is None
    assert graph.nodes["parcel.parcel.engine"].file == "elsewhere/engine.py"
    assert not has_same_name_package(graph, "parcel")


@pytest.mark.parametrize("deep", [False, True])
def test_direct_attribute_reads_follow_the_same_binding(tmp_path, deep):
    root = fixture(tmp_path)
    write(root, "parcel/models/engine.py", "FLAG = True\n")
    write(root, "models/engine.py", "FLAG = False\n")
    write(root, "parcel/flags.py", """\
import parcel.models.engine as ambiguous
from .models import engine as relative
def read():
    return ambiguous.FLAG, relative.FLAG
def read_local():
    import parcel.models.engine as ambiguous_local
    return ambiguous_local.FLAG
""")
    graph = extract(root, deep=deep)
    assert {e.target for e in edges(graph, "accesses", "parcel.parcel.flags.read")} == {
        ENGINE + ".FLAG"}
    assert not edges(graph, "accesses", "parcel.parcel.flags.read_local")


def test_build_and_stored_stats_diagnostic(tmp_path, capsys):
    root = fixture(tmp_path)
    write(root, "models/engine.py", "def ship(): pass\n")
    out = tmp_path / "graph.json"
    assert main(["build", str(root), "-o", str(out), "--mode", "full"]) == 0
    err = capsys.readouterr().err
    assert "ambiguous same-name package import" in err
    assert "parcel.launch imports parcel.models.engine.ship" in err
    graph = store.load(str(out))
    response = Session(graph).handle({"op": "stats"})
    assert response["answer_format"] == 13
    stats = response["result"]
    diagnostic = next(d for d in stats["diagnostics"] if d["code"] == "ambiguous_imports")
    assert diagnostic["imports"] == graph.provenance["inputs"]["ambiguous_imports"]
    assert stats["schema"] == "0.13"
    del graph.provenance["inputs"]["ambiguous_imports"]
    stats = Session(graph).handle({"op": "stats"})["result"]
    assert all(d["code"] != "ambiguous_imports" for d in stats.get("diagnostics", []))


@pytest.mark.parametrize("deep", [False, True])
def test_incremental_add_and_remove_collision(tmp_path, deep):
    root = fixture(tmp_path)
    write(root, "facade_user.py",
          "from parcel.parcel import ship\ndef run(): ship()\n")
    for n in range(20):
        write(root, f"padding_{n}.py")
    scope = resolve_scope(root, use_git=False)
    graph = extract(root, deep=deep)
    assert facts(graph, "calls", "parcel.facade_user.run") == {(SHIP, "imported")}
    if not deep:
        assert store.dumps(graph) == store.dumps(extract(root))
    collision = root / "models" / "engine.py"
    for add in (True, False):
        if add:
            write(root, "models/engine.py", "def ship(): pass\n")
        else:
            collision.unlink()
        new_scope = resolve_scope(root, use_git=False)
        graph, info = update_graph(graph, root, scope, new_scope, deep=deep)
        scope = new_scope
        assert info["mode"] == "incremental"
        assert {"parcel.launch", "parcel.parcel.sub.start", "parcel.facade_user"} <= set(
            info["affected"])
        full = extract(root, deep=deep)
        assert graph.provenance["inputs"] == full.provenance["inputs"]
        if not deep:
            assert store.dumps(full) == store.dumps(extract(root))
        for source in ("parcel.launch", "parcel.parcel.sub.start", "parcel.facade_user"):
            for kind in ("imports", "export"):
                assert edges(graph, kind, source) == edges(full, kind, source)
            assert edges(graph, "calls", source + ".run") == edges(full, "calls", source + ".run")
            assert facts(graph, "calls", source + ".run") == (
                set() if add else {(SHIP, "imported")})
    unchanged, info = update_graph(graph, root, scope, scope, deep=deep)
    assert unchanged is graph
    assert info == {"mode": "unchanged", "affected": []}
