"""Run manually with python3 verify_adapter.py."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import collect

A, B, C = "src/a.rs", "src/b.rs", "src/c.rs"
WARNING = {
    "level": 40,
    "time": 123,
    "msg": "GitNexus: FTS extension unavailable; continuing without FTS features. "
           "load-only policy (no install attempted); LOAD fts failed: Binder exception: "
           "Extension: fts is an official extension and has not been installed. "
           "You can install it by: install fts.",
}


class AdapterChecks(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_warning_scope(self):
        path = self.root / "output.json"
        path.write_text("[]")
        err = path.with_suffix(".err")
        warning = json.dumps(WARNING)
        err.write_text(warning + "\n")
        self.assertEqual(collect.read_json(path, gitnexus=True), [])
        with self.assertRaises(ValueError):
            collect.read_json(path)
        for stderr in (
            WARNING["msg"], warning[:-1],
            json.dumps(dict(WARNING, level=50)),
            json.dumps(dict(WARNING, msg=WARNING["msg"] + " extra")),
            json.dumps(dict(WARNING, truncated=True)),
            warning + "\n" + json.dumps({"level": 50, "msg": "connection lost"}),
            warning + "\nerror: query failed",
            "results truncated\n" + warning,
        ):
            with self.subTest(stderr=stderr), self.assertRaises(ValueError):
                err.write_text(stderr)
                collect.read_json(path, gitnexus=True)

    def test_invalid_json(self):
        path = self.root / "output.json"
        for raw in ('{"cycles": [', '[] trailing', '{"count": 0, "count": 1}'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                path.write_text(raw)
                collect.read_json(path, gitnexus=True)

    def test_imports(self):
        table = f"| fa | fb |\n| --- | --- |\n| {A} | {B} |"
        data = {"markdown": table, "row_count": 1}
        self.assertEqual(collect.gitnexus_imports(data), [[A, B]])
        for count in (True, "1", -1, 0, 2, collect.IMPORT_LIMIT):
            with self.subTest(count=count), self.assertRaises(ValueError):
                collect.gitnexus_imports(dict(data, row_count=count))
        with self.assertRaises(ValueError):
            collect.gitnexus_imports(dict(data, markdown=table[:-1]))

    def test_paths_and_codegraph_counts(self):
        with self.assertRaises(ValueError):
            collect.check_files([[A, C]], {A, B})
        for group in ([A, A, B], [A, "src/../b.rs"], [A, "/src/b.rs"]):
            with self.subTest(group=group), self.assertRaises(ValueError):
                collect.cycle_sets("cg", {"count": 1, "cycles": [group]}, "1")
        with self.assertRaises(ValueError):
            collect.cycle_sets("cg", {"count": 2, "cycles": [[A, B]]}, "1")

    def test_gitnexus_cycles(self):
        data = dict(status="cycles_found", enumeration="complete", cycleCount=2,
                    componentCount=1, cycles=[{"files": [A, B, A]}, {"files": [B, C, B]}])
        self.assertEqual(collect.cycle_sets("gn", data, "1"), [[A, B], [B, C]])
        for change in (dict(cycleCount=1), dict(componentCount=2), dict(componentCount=True),
                       dict(enumeration="truncated"), dict(status="clean"),
                       dict(cycles=[{"files": [A, B, B, A]}], cycleCount=1)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                collect.cycle_sets("gn", data | change, "1")
        with self.assertRaises(ValueError):
            collect.cycle_sets("gn", data, "0")

    def test_fixture_reference(self):
        nodes = '''digraph {
"x" [label="x"]; // "crate" node
"x::a" [label="a"]; // "mod" node
"x::b" [label="b"]; // "mod" node
'''
        empty = nodes + "}"
        edge = nodes + '"x::a" -> "x::b" [label="uses"];\n}'
        reports = {tool: dict(exit=0, components=[], imports=[]) for tool in ("gitnexus", "codegraph")}
        for name in ("ordinary", "qualified-call"):
            root = self.root / name
            (root / "src").mkdir(parents=True)
            (root / "Cargo.toml").write_text('[package]\nname = "x"\n')
            for path in ("src/lib.rs", A, B):
                (root / path).touch()
            expected = {name: [[A, B]]}
            qualified = name.startswith("qualified-")
            with self.assertRaisesRegex(ValueError, "unexpected reference uses"):
                collect.score(root, edge if qualified else empty, reports, expected)
            result = collect.score(root, empty if qualified else edge, reports, expected)
            self.assertEqual(result["uses"], [] if qualified else [(A, B)])
            if qualified:
                self.assertEqual(result["expected_source_pairs"], [(A, B)])
                self.assertEqual(result["import_cycle_recall"], "out_of_scope")


if __name__ == "__main__":
    unittest.main()
