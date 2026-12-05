"""Run the R1-C153 counterfactual on pinned application scopes."""

import argparse
from importlib.metadata import version
import json
from pathlib import Path
import tempfile

from measure import public, synthetic


APPLICATIONS = (
    ("changedetection", "e193e7d75c28651065bac40070994009e6d26f0e", "changedetectionio",
     ("tests", "example_plugins")),
    ("httpie", "2105caa49bae87c5809c274e407619a0de2639d1", "httpie", ()),
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name, _, _, _ in APPLICATIONS:
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    assert version("codmap") == "0.0.54", version("codmap")
    with tempfile.TemporaryDirectory(prefix="r1c153-apps-") as temp:
        results = {"version": version("codmap"), "synthetic": synthetic(Path(temp))}
        for name, revision, layout, excluded in APPLICATIONS:
            checkout = getattr(args, name).resolve()
            assert (checkout / layout / "__init__.py").is_file(), (checkout, layout)
            assert not any((checkout / layout / directory).exists() for directory in excluded), excluded
            results[name] = {"package": layout, "excluded": excluded,
                             **public(checkout, revision, layout)}
    print(json.dumps(results, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
