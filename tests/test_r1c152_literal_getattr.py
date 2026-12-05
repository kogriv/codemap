"""R1-C152: bounded source proof, caller evidence, and incremental retention."""

import json
import runpy
from pathlib import Path

import pytest

from codemap.cli import main
from codemap.extract import extract
from codemap.model import confidence_of
from codemap.query import Query
from codemap.serve.session import Session
from tests.fixtures.literal_getattr import Runner, inline, repeated
from tests.test_r1c86_incremental_repo_scope import _git_repo, _mode, _modules, _same

FIX = Path(__file__).parent / "fixtures" / "literal_getattr"
ACTIVE = "literal_getattr.Active._dispatch"
SPARE = "literal_getattr.Spare._dispatch"


@pytest.mark.parametrize("deep", [False, True])
def test_literal_getattr_caller_evidence_and_outer_call_shape(deep):
    assert inline() == 23 and Runner().local() == 19 and repeated()[0] == 19
    graph = extract(FIX, deep=deep)
    edges = [e for e in graph.edges if e.extras.get("resolution") == "literal-getattr"]
    expected = {
        "literal_getattr.Runner.local": {"posargs": [0], "kwargs": ["extra"]},
        "literal_getattr.inline": {"posargs": [1], "kwargs": ["extra"]},
        "literal_getattr.splat": {"splat": True},
        "literal_getattr.repeated": {"callsites": 2, "posargs": [0, 1], "kwargs": ["extra"]},
    }
    assert len(edges) == len(expected)
    for edge in edges:
        assert edge.type == "calls" and edge.target == ACTIVE
        assert confidence_of(edge) == "inferred"
        assert edge.extras == {
            "resolution": "literal-getattr", "callsites": 1, **expected[edge.source],
        }
    assert graph.nodes["literal_getattr.inline"].extras["calls"] == {
        "out": 4, "resolved": 3, "external": 1, "unresolved": 0, "dynamic": 0,
    }
    query = Query(graph)
    assert query.callers("literal_getattr.identity") == ["literal_getattr.inline"]
    assert {row["id"] for row in query.dead_code(min_confidence="high")} == {SPARE}

    session = Session(graph)
    request = {"op": "callers", "args": {"symbol": ACTIVE}}
    answer = session.handle(request)
    assert answer["result"] == sorted(expected)
    request["args"]["min_confidence"] = "exact"
    assert session.handle(request)["result"] == []


CONTROLS = '''
class Active:
    def _dispatch(self):
        return 17

class Spare:
    def _dispatch(self):
        return 42

class CustomLookup:
    def __getattribute__(self, name):
        return lambda: 0

    def _dispatch(self):
        return 17

class Property:
    @property
    def _dispatch(self):
        return lambda: 0

class CustomNew:
    def __new__(cls):
        return Spare()

    def _dispatch(self):
        return 17

class CustomInit:
    def __init__(self):
        self._dispatch = lambda: 0

    def _dispatch(self):
        return 17

class Subclass(Active):
    def _dispatch(self):
        return 17

class Duplicate:
    def _dispatch(self):
        return 17

    def _dispatch(self):
        return 42

class Replaced:
    def _dispatch(self):
        return 17

Replaced._dispatch = lambda self: 42

class Rebound:
    def _dispatch(self):
        return 17

Rebound = Spare

def by_parameter(receiver):
    return getattr(receiver, "_dispatch")()

def by_conditional(flag):
    if flag:
        receiver = Active()
    return getattr(receiver, "_dispatch")()

def by_multiple(flag):
    receiver = Active()
    if flag:
        receiver = Spare()
    return getattr(receiver, "_dispatch")()

def by_local_mutation():
    receiver = Active()
    receiver._dispatch = lambda: 0
    return getattr(receiver, "_dispatch")()

def by_alias_overwrite():
    receiver = Active()
    alias = receiver
    alias._dispatch = lambda: 41
    return getattr(receiver, "_dispatch")()

def overwrite(instance):
    instance._dispatch = lambda: 43

def by_argument_escape():
    receiver = Active()
    overwrite(instance=receiver)
    return getattr(receiver, "_dispatch")()

def by_shadowed_hasattr():
    receiver = Active()
    hasattr = lambda obj, name: overwrite(obj)
    hasattr(receiver, "_dispatch")
    return getattr(receiver, "_dispatch")()

def by_storage_escape():
    receiver = Active()
    saved = [receiver]
    saved[0]._dispatch = lambda: 45
    return getattr(receiver, "_dispatch")()

def by_nested_mutation():
    receiver = Active()
    def replace():
        nonlocal receiver
        receiver = Spare()
    replace()
    return getattr(receiver, "_dispatch")()

def by_assignment_in_default():
    receiver = Active()
    def replace(value=(receiver := Spare())):
        pass
    return getattr(receiver, "_dispatch")()

def by_shadowed_getter():
    getattr = lambda *args: lambda: 0
    return getattr(Active(), "_dispatch")()

def by_import_shadow():
    from builtins import vars as getattr
    return getattr(Active(), "_dispatch")()

def by_shadowed_class(Active=Spare):
    return getattr(Active(), "_dispatch")()

def by_hasattr():
    return hasattr(Active(), "_dispatch")

def run_controls():
    return by_hasattr(), by_shadowed_getter()

def by_computed_name():
    return getattr(Active(), "_dis" + "patch")()

def by_default():
    return getattr(Active(), "_dispatch", None)()

def by_saved_reference():
    saved = getattr(Active(), "_dispatch")
    return saved()

def by_custom_lookup():
    return getattr(CustomLookup(), "_dispatch")()

def by_property():
    return getattr(Property(), "_dispatch")()

def by_custom_new():
    return getattr(CustomNew(), "_dispatch")()

def by_custom_init():
    return getattr(CustomInit(), "_dispatch")()

def by_subclass():
    return getattr(Subclass(), "_dispatch")()

def by_duplicate():
    return getattr(Duplicate(), "_dispatch")()

def by_replaced_method():
    return getattr(Replaced(), "_dispatch")()

def by_rebound_class():
    return getattr(Rebound(), "_dispatch")()

def by_nested():
    def inner():
        return getattr(Active(), "_dispatch")()
    return inner()

def by_lambda():
    return (lambda Active: getattr(Active(), "_dispatch")())(Spare)

def by_comprehension():
    return [getattr(Active(), "_dispatch")() for Active in [Spare]]
'''


@pytest.mark.parametrize("deep", [False, True])
def test_declines_ambiguous_bindings_and_other_shapes(tmp_path, deep):
    pkg = tmp_path / "controls"
    pkg.mkdir()
    (pkg / "__init__.py").write_text(CONTROLS)
    (pkg / "shadow.py").write_text('''
class Active:
    def _dispatch(self):
        return 17

def getattr(receiver, member):
    return lambda: 42

def by_module_shadow():
    return getattr(Active(), "_dispatch")()
''')
    (pkg / "patched.py").write_text('''
import builtins as bt

class Active:
    def _dispatch(self):
        return 17

bt.getattr = lambda *args: lambda: 42

def by_builtin_replacement():
    return getattr(Active(), "_dispatch")()
''')
    runtime = runpy.run_path(str(pkg / "__init__.py"))
    assert runtime["by_alias_overwrite"]() == 41
    assert runtime["by_argument_escape"]() == 43
    assert runtime["by_storage_escape"]() == 45

    graph = extract(pkg, deep=deep)
    assert not [e for e in graph.edges if e.extras.get("resolution") == "literal-getattr"]
    assert not [e for e in graph.edges if e.type == "calls" and e.target.endswith("._dispatch")]
    # The shadowed getter is still an ordinary internal call.
    assert Query(graph).callers("controls.shadow.getattr") == ["controls.shadow.by_module_shadow"]


@pytest.mark.parametrize("options", [[], ["--deep", "--repeat", "2"]], ids=["fast", "repeated-deep"])
def test_actual_incremental_build_retains_retargets_and_drops_call(tmp_path, monkeypatch, capsys, options):
    classes = (FIX / "__init__.py").read_text().split("class Runner:")[0]
    call = '    return getattr(Active(), "_dispatch")()\n'
    prefix = classes + "def run():\n"
    root = _git_repo(tmp_path, {**_modules("pkg"), "pkg/runner.py": prefix + call})
    monkeypatch.chdir(root)
    build = ["build", "pkg", *options]
    assert main(build + ["-o", "i.json"]) == 0

    def check_target(target):
        stored = json.loads((root / "i.json").read_text())
        edges = [e for e in stored["edges"]
                 if e["extras"].get("resolution") == "literal-getattr"]
        if target is None:
            assert edges == []
        else:
            assert edges == [{
                "type": "calls", "source": "pkg.runner.run", "target": target,
                "extras": {"resolution": "literal-getattr", "callsites": 1, "posargs": [0]},
            }]
        if options:
            assert stored["provenance"]["samples"]["runs"] == 2

    check_target("pkg.runner.Active._dispatch")
    edits = [
        ("pkg/m2.py", "def f2():\n    return 22\n", "pkg.runner.Active._dispatch"),
        ("pkg/runner.py", prefix + call.replace("Active()", "Spare()"), "pkg.runner.Spare._dispatch"),
        ("pkg/runner.py", prefix + "    return None\n", None),
    ]
    for file, source, target in edits:
        (root / file).write_text(source)
        capsys.readouterr()
        assert main(build + ["--incremental", "-o", "i.json"]) == 0
        assert _mode(capsys) == "incremental"
        check_target(target)
        assert main(build + ["-o", "f.json"]) == 0
        assert _same(root / "i.json", root / "f.json")
