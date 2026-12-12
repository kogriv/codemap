"""Generate independent R1-C113 library crates and expected source-level file pairs.

expected.json includes qualified calls, which express dependencies without
imports. Exclude those cases when scoring import edges.
"""

import argparse
import json
from pathlib import Path

MANIFEST = """[package]
name = "cycle_probe"
version = "0.1.0"
edition = "2021"

[workspace]
"""


def main(out: Path) -> None:
    expected = {}

    def write_case(name, files, parent, child, reciprocal=True):
        root = out / name
        for path, source in {"Cargo.toml": MANIFEST, **files}.items():
            target = root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(source, encoding="utf-8")
        edges = [[parent, child]]
        if reciprocal:
            edges.append([child, parent])
        expected[name] = sorted(edges)

    lib = "src/lib.rs"
    for layout, parent, child, absolute in [
        ("root", lib, "src/child.rs", "crate"),
        ("nested", "src/parent/mod.rs", "src/parent/child.rs", "crate::parent"),
    ]:
        for spelling, upward in [("super", "super"), ("crate", absolute)]:
            for qualified in (False, True):
                files = {lib: "pub mod parent;\n"} if layout == "nested" else {}
                down_use = "" if qualified else "use self::child::child_value;\n"
                up_use = "" if qualified else f"use {upward}::parent_value;\n"
                down = "self::child::child_value" if qualified else "child_value"
                up = f"{upward}::parent_value" if qualified else "parent_value"
                files[parent] = (
                    f"pub mod child;\n{down_use}\n"
                    "pub fn parent_value() -> u32 { 1 }\n"
                    f"pub fn run() -> u32 {{ {down}() }}\n"
                )
                files[child] = f"{up_use}\npub fn child_value() -> u32 {{ {up}() + 1 }}\n"
                prefix = "qualified-" if qualified else ""
                write_case(f"{prefix}{layout}-{spelling}", files, parent, child)

                if qualified:
                    continue
                if layout == "nested":
                    flat = "src/parent.rs"
                    files[flat] = files.pop(parent)
                    write_case(f"flat-{spelling}", files, flat, child)
                else:
                    grouped = f"use {upward}::{{parent_value}};\n"
                    files[child] = files[child].replace(up_use, grouped, 1)
                    write_case(f"grouped-{spelling}", files, parent, child)

    left, right = "src/left.rs", "src/right.rs"
    for name in ("siblings", "one-way"):
        reciprocal = name == "siblings"
        files = {
            lib: "pub mod left;\npub mod right;\n",
            left: (
                "use crate::right::right_value;\n\n"
                "pub fn left_value() -> u32 { 1 }\n"
                "pub fn run() -> u32 { right_value() }\n"
            ),
            right: (
                "use crate::left::left_value;\n\n"
                "pub fn right_value() -> u32 { left_value() + 1 }\n"
                if reciprocal else "pub fn right_value() -> u32 { 1 + 1 }\n"
            ),
        }
        write_case(name, files, left, right, reciprocal)

    (out / "expected.json").write_text(
        json.dumps(expected, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out_dir", type=Path)
    main(parser.parse_args().out_dir)
