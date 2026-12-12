"""Score normalized cycle reports against cargo-modules file-level uses.

Imports are a separate diagnostic. cargo-modules 0.27.0 omits qualified
calls without use syntax. Indexes may include declarations or inactive code.
"""

import argparse
import json
import re
import sys
import tomllib
from pathlib import Path

# score_cycles itself imports the older sibling score.py by its bare name.
# Put that directory ahead of this script's directory before loading it.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from score_cycles import merge, sccs  # noqa: E402
from truth_modules import EDGE, NODE  # noqa: E402

Edge = tuple[str, str]


def reference(root: Path, dot: str) -> set[Edge]:
    manifest = tomllib.loads((root / "Cargo.toml").read_text(encoding="utf-8"))
    crate = manifest.get("lib", {}).get("name") or manifest["package"]["name"].replace("-", "_")
    if not (root / "src/lib.rs").is_file():
        raise ValueError(f"{root}: missing src/lib.rs")
    if not re.search(r"(?m)^\s*(?:strict\s+)?digraph\b[^{}]*\{", dot) or not dot.rstrip().endswith("}"):
        raise ValueError("expected a complete cargo-modules digraph")

    modules = set()
    uses = set()
    for number, line in enumerate(dot.splitlines(), 1):
        if node := NODE.match(line):
            if node[2] in ("crate", "mod"):
                modules.add(node[1])
        elif edge := EDGE.match(line):
            if edge[3] == "uses":
                uses.add((edge[1], edge[2]))
        elif "->" in line or (line.lstrip().startswith('"') and "[label=" in line):
            raise ValueError(f"unrecognized DOT record on line {number}: {line}")
    if crate not in modules:
        raise ValueError(f"missing crate node {crate!r} in DOT")

    # Index only file-backed module nodes. Skipping inline modules here
    # folds their items into the nearest file-backed ancestor on lookup.
    files = {crate: "src/lib.rs"}
    for module in sorted(modules):
        if not module.startswith(crate + "::"):
            continue
        base = Path("src", *module.split("::")[1:])
        candidates = [p for p in (base.with_suffix(".rs"), base / "mod.rs") if (root / p).is_file()]
        if len(candidates) > 1:
            raise ValueError(f"ambiguous files for {module}: {candidates}")
        if candidates:
            files[module] = candidates[0].as_posix()

    folded = set()
    for a, b in uses:
        source, target = enclosing_file(a, files), enclosing_file(b, files)
        if source and target and source != target:
            folded.add((source, target))
    return folded


def enclosing_file(item: str, files: dict[str, str]) -> str | None:
    while item:
        if item in files:
            return files[item]
        item = item.rpartition("::")[0]
    return None


def rows(value, label: str, *, pairs: bool) -> list[list[str]]:
    if not isinstance(value, list):
        raise ValueError(f"{label}: expected a list")
    for row in value:
        if not isinstance(row, list) or (len(row) != 2 if pairs else len(row) < 2):
            raise ValueError(f"{label}: invalid file group {row!r}")
        for path in row:
            if (not isinstance(path, str) or not path.startswith("src/") or not path.endswith(".rs")
                    or "\\" in path or not path.isprintable()
                    or any(part in ("", ".", "..") for part in path.split("/"))):
                raise ValueError(f"{label}: expected a relative Rust source path, got {path!r}")
        if not pairs and len(set(row)) < 2:
            raise ValueError(f"{label}: expected at least two distinct files")
    return value


def compare(name, report, truth, edges):
    if not isinstance(report, dict) or type(report.get("exit")) is not int:
        raise ValueError(f"{name}: expected an object with integer exit status")
    if report.get("error") or report.get("parser_error"):
        raise ValueError(f"{name}: tool or parser failure: {report}")
    cycles = rows(report["components"], f"{name}.components", pairs=False)
    components = sorted(merge([set(c) for c in cycles]), key=sorted)
    imports = {(a, b) for a, b in rows(report["imports"], f"{name}.imports", pairs=True) if a != b}
    matches = []
    for group in truth:
        overlaps = [c for c in components if group & c]
        if group in overlaps:
            status = "exact"
        elif any(group < c for c in overlaps):
            status = "strict_superset"
        elif overlaps:
            status = "partial"
        else:
            status = "missing"
        matches.append({"scc": sorted(group), "status": status, "overlaps": [sorted(c) for c in overlaps]})
    return {
        "exit": report["exit"],
        "components": [sorted(c) for c in components],
        "per_truth_component": matches,
        "unrelated_components": [sorted(c) for c in components if not any(c & t for t in truth)],
        "imports": sorted(imports),
        "imports_missing_vs_uses": sorted(edges - imports),
        "imports_extra_vs_uses": sorted(imports - edges),
    }


def score(root: Path, dot: str, reports: dict, expected: dict) -> dict:
    edges = reference(root, dot)
    qualified = root.name.startswith("qualified-")
    if root.name != "bytes":
        if root.name not in expected:
            raise ValueError(f"{root.name}: missing fixture source pairs")
        wanted = {tuple(pair) for pair in rows(expected[root.name], root.name, pairs=True)}
        # Keep the fixture's call directions separate from the native reference.
        native = set() if qualified else wanted
        if edges != native:
            raise ValueError(f"{root.name}: unexpected reference uses, "
                             f"missing={sorted(native - edges)}, extra={sorted(edges - native)}")

    if not isinstance(reports, dict) or set(reports) != {"codegraph", "gitnexus"}:
        raise ValueError("tools JSON must map codegraph and gitnexus to their reports")
    truth = sorted(sccs(edges), key=sorted)
    result = {
        "uses": sorted(edges),
        "reciprocal_pairs": sorted((a, b) for a, b in edges if a < b and (b, a) in edges),
        "sccs": [sorted(c) for c in truth],
        "tools": {name: compare(name, report, truth, edges) for name, report in reports.items()},
    }
    if qualified:
        result["import_cycle_recall"] = "out_of_scope"
        result["expected_source_pairs"] = sorted(wanted)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case_dir", type=Path)
    parser.add_argument("dot_path", type=Path)
    parser.add_argument("tools_json", type=Path)
    args = parser.parse_args()
    root = args.case_dir.absolute()
    expected_path = root.parent / "expected.json"
    expected = json.loads(expected_path.read_text(encoding="utf-8")) if expected_path.exists() else {}
    if not isinstance(expected, dict):
        raise ValueError("expected.json must map case names to directed file pairs")
    reports = json.loads(args.tools_json.read_text(encoding="utf-8"))
    result = score(root, args.dot_path.read_text(encoding="utf-8"), reports, expected)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
