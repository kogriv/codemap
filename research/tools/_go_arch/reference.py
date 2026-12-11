"""Compute expected production scope independently from saved go list output."""

import argparse
import json
import re
from pathlib import Path


def load_packages(path):
    decoder = json.JSONDecoder()
    stream = path.read_text()
    packages = {}
    offset = 0
    content = re.compile(r"\S")
    while match := content.search(stream, offset):
        package, offset = decoder.raw_decode(stream, match.start())
        if package.get("Incomplete") or package.get("Error"):
            raise ValueError(f"incomplete Go metadata in {path.name}")
        if (package.get("Module") or {}).get("Main"):
            packages[package["ImportPath"]] = package
    if not packages:
        raise ValueError(f"no main-module packages in {path.name}")
    return packages


def closure(packages, seeds):
    reached = packages.keys() & seeds
    levels = {package: 0 for package in reached}
    depth = 1
    while True:
        next_level = {
            path
            for path, package in packages.items()
            if path not in reached and reached.intersection(package.get("Imports", ()))
        }
        if not next_level:
            return levels
        levels.update(dict.fromkeys(next_level, depth))
        reached.update(next_level)
        depth += 1


def verify_review(path, rows, base, head):
    review = json.loads(path.read_text())
    module = next(iter(head.values()))["Module"]["Path"]

    def qualified(package):
        return module if package == "." else f"{module}/{package}"

    actual = {}
    for item in review["impact"]:
        side = item["snapshot"]
        package = qualified(item["package"])
        chain = [qualified(element) for element in item["chain"]]
        graph = {"base": base, "head": head}[side]
        distance = item["distance"]
        if (len(chain) != distance + 1 or chain[-1] != package
                or rows.get(chain[0], {}).get(side) != 0
                or any(dependency not in graph[consumer].get("Imports", ())
                       for dependency, consumer in zip(chain, chain[1:]))):
            raise ValueError(f"{path.name} has an invalid {side} impact chain")
        seen = actual.setdefault(package, {})
        if side in seen:
            raise ValueError(f"{path.name} has duplicate {side} impact")
        seen[side] = distance
    if actual != rows:
        raise ValueError(f"{path.name} has a different reverse closure")

    classifications = {0: "changed_packages", 1: "direct_dependents", 2: "transitive_dependents"}
    for distance, field in classifications.items():
        expected = {package for package, sides in rows.items() if min(min(sides.values()), 2) == distance}
        if {qualified(package) for package in review[field]} != expected:
            raise ValueError(f"{path.name} has a different {field} set")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--head", type=Path, required=True)
    parser.add_argument("--base-seed", action="append", default=[])
    parser.add_argument("--head-seed", action="append", default=[])
    parser.add_argument("--review", type=Path)
    args = parser.parse_args()
    base_packages, head_packages = load_packages(args.base), load_packages(args.head)
    base = closure(base_packages, set(args.base_seed))
    head = closure(head_packages, set(args.head_seed))
    rows = {
        path: {side: levels[path] for side, levels in (("base", base), ("head", head)) if path in levels}
        for path in sorted(base.keys() | head.keys())
    }
    if args.review:
        verify_review(args.review, rows, base_packages, head_packages)
    print(json.dumps(rows, indent=2))


if __name__ == "__main__":
    main()
