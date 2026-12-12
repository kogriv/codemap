"""Replay R1-C136 discovery pairs and compute hindsight bounds against ablation."""

import argparse
import gzip
import hashlib
import json
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "r1c132"))
from compare import compare, explicit_pairs, load_graph

PROJECTS = {
    "click": ("cf19179e8e2fd54c601378cec9e0d21bb12b6fb1", "src/click", 646),
    "rich": ("6ac483cbea39cab124dfd3483bba70ffafb71050", "rich", 1240),
    "jinja": ("15206881c006c79667fe5154fe80c01c65410679", "src/jinja2", 1476),
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def samples(directory):
    with gzip.open(directory / "samples.jsonl.gz", "rt") as stream:
        return [json.loads(line) for line in stream]


def check(condition, label):
    if not condition:
        raise ValueError(f"mismatch: {label}")


def replay(run, archive, name, traces, src, evidence=None):
    rows = [r for r in archive if r.get("project") == name]
    case, = [r for r in rows if r["phase"] == "case"]
    build, = [r for r in rows if r["phase"] == "build"
              and r["tier"] == "deep" and r["variant"] == "candidate"]
    path = run / name / "candidate-deep.json"
    revision, _, expected = PROJECTS[name]
    check(case["revision"] == revision, "archived revision")
    check([digest(t) for t in traces] == case["traces_sha256"], "trace digests")
    check(digest(path) == build["graph_sha256"], "graph digest")

    graph, _, calls, _, _ = load_graph(path)
    base, overrides = set(), []
    for edge in graph["edges"]:
        if edge["type"] != "calls":
            continue
        pair = edge["source"], edge["target"]
        extras = edge["extras"]
        resolution = extras.get("resolution")
        if resolution == "override":
            overrides.append(pair)
        else:
            base.add(pair)
            if evidence is None:
                continue
            for site in extras.get("override_sites") or ():
                evidence[group(pair)].add((pair[1], resolution, site.get("bound"),
                                           site.get("infer"), tuple(sorted(site["classes"]))))
    novel = set(overrides) - base
    check(base | novel == set(calls), "scored pairs")
    check(len(overrides) == case["override_edges"] and
          len(set(overrides)) == case["override_pairs"], "override counts")

    explicit = explicit_pairs(path, traces)
    check(len(explicit) == expected, "pinned explicit count")
    report = compare(path, traces, src)
    outcomes = {(f, t): report["edge_outcomes"][f"{f} -> {t}"] for f, t in calls}
    check(report["recall"]["explicit"]["found"] == len(explicit.intersection(calls)),
          "scorer hits")
    check(report["precision"]["outcomes"] == Counter(outcomes.values()), "scorer outcomes")
    check(all(outcomes[p] == "confirmed" for p in explicit.intersection(calls)), "explicit hits")

    # The scorer judges each pair independently of the other static calls.
    def counts(pairs):
        return dict(Counter(outcomes[p] for p in pairs))

    for key, pairs in (("ablated_deep", base), ("candidate_deep", set(calls))):
        saved = case[key]
        check((saved["pairs"], saved["found"]) == (expected, len(explicit & pairs)),
              f"{key} explicit counts")
        check(saved["precision_outcomes"] == counts(pairs), f"{key} precision")
    check(case["novel_pairs"] == len(novel) and case["novel_outcomes"] == counts(novel),
          "novel counts")
    return explicit, {p: outcomes[p] for p in base}, {p: outcomes[p] for p in novel}


def group(pair):
    caller, target = pair
    return caller, target.rsplit(".", 1)[-1]


def best_gain(groups, confirmed, decided):
    # Precision floor = (100*C - 3*D)/(100*D). Keep the largest
    # cross-multiplied margin for each exact hit count, including losses.
    floor = 100 * confirmed - 3 * decided
    best = {0: 3 * decided * decided}
    for counts in groups:
        c, x = counts["confirmed"], counts["contradicted"]
        delta = 100 * decided * c - floor * (c + x)
        for hits, margin in list(best.items()):
            new = hits + counts["hits"]
            if new not in best or margin + delta > best[new]:
                best[new] = margin + delta
    return max(h for h, margin in best.items() if margin >= 0)


def bounds(explicit, base, v2, union, evidence):
    total = len(explicit)
    needed = (5 * total + 99) // 100
    baseline = Counter(base.values())
    confirmed = baseline["confirmed"]
    decided = confirmed + baseline["contradicted"]
    groups = defaultdict(Counter)
    targets = defaultdict(set)
    for pair, outcome in union.items():
        identity = group(pair)
        targets[identity].add(pair[1])
        counts = groups[identity]
        counts["hits"] += pair in explicit
        counts[outcome] += 1

    signatures = []
    shared, singletons = defaultdict(Counter), defaultdict(Counter)
    fully_decided = []
    for identity, counts in sorted(groups.items()):
        caller, method = identity
        pool = tuple(sorted(targets[identity]))
        sites = tuple(sorted(evidence.get(identity, ()), key=json.dumps))
        signatures.append({"caller": caller, "method": method, "targets": pool,
                           "sites": [{"target": t, "resolution": r, "bound": b,
                                      "infer": i, "classes": classes}
                                     for t, r, b, i, classes in sites]})
        # Missing evidence cannot establish equivalence across callers.
        key = (pool, sites) if sites else identity
        shared[key].update(counts)
        singletons[key if len(pool) == 1 else identity].update(counts)
        if counts["confirmed"] + counts["contradicted"] == len(pool):
            fully_decided.append(counts)

    def bound(hits):
        return {"max_explicit_gain": hits, "recall_gain_pp": 100 * hits / total,
                "pass_both": hits >= needed}

    def grouped(options):
        return bound(best_gain(options, confirmed, decided))

    # Individual filters can keep all explicit hits without any contradictions.
    return {"explicit_pairs": total, "baseline_found": len(explicit.intersection(base)),
            "baseline_outcomes": dict(baseline), "required_gain": needed,
            "v2": bound(len(explicit.intersection(v2))),
            "union": bound(len(explicit.intersection(union))),
            "union_groups": len(groups),
            "grouped_union": grouped(groups.values()),
            "receiver_signatures": signatures,
            "shared_union": {"groups": len(shared), **grouped(shared.values())},
            "singleton_shared_union": {"groups": len(singletons), **grouped(singletons.values())},
            "grouped_union_fully_decided": grouped(fully_decided)}


def diagnose(name, attempts, home):
    revision, package, _ = PROJECTS[name]
    checkout = home / name / "src"
    git = ["git", "--no-optional-locks", "-C", checkout]
    check(subprocess.check_output([*git, "rev-parse", "HEAD"], text=True).strip() == revision,
          "checkout revision")
    check(not subprocess.check_output([*git, "status", "--porcelain", "--untracked-files=all",
                                       "--", package]), "dirty package")
    traces = [home / name / f"trace{i}.json" for i in (1, 2)]
    src = (checkout / package).parent
    evidence = defaultdict(set)
    explicit, base, v1 = replay(*attempts[0], name, traces, src)
    second, ablated, v2 = replay(*attempts[1], name, traces, src, evidence)
    check(explicit == second, "explicit pair parity")
    check(base == ablated, "ablated pairs or judgments")
    check(all(v1[p] == v2[p] for p in v1.keys() & v2.keys()), "retained judgments")

    union = {**v1, **v2}
    novel = []
    summary = {k: Counter(explicit=0, pairs=0) for k in ("removed", "retained", "added")}
    for pair, outcome in sorted(union.items()):
        status = "removed" if pair not in v2 else "added" if pair not in v1 else "retained"
        summary[status]["pairs"] += 1
        summary[status]["explicit"] += pair in explicit
        summary[status][outcome] += 1
        novel.append({"caller": pair[0], "target": pair[1], "status": status,
                      "explicit": pair in explicit, "outcome": outcome})

    static = base.keys() | v2.keys()
    names = {group(p) for p in static}
    misses = []
    categories = Counter(removed=0, other_same_name=0, other=0)
    for pair in sorted(explicit - static):
        category = "removed" if pair in v1 else "other_same_name" if group(pair) in names else "other"
        categories[category] += 1
        misses.append({"caller": pair[0], "target": pair[1], "category": category})
    return {"revision": revision, "novel": novel, "summary": summary,
            "v2_misses": misses, "v2_miss_counts": categories,
            "bounds": bounds(explicit, base, v2, union, evidence)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("v1_run", "v2_run", "trace_home"):
        parser.add_argument(arg, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    results = HERE / "results"
    attempts = [(args.v1_run, samples(results)), (args.v2_run, samples(results / "v2"))]
    report = {}
    for name in PROJECTS:
        try:
            report[name] = diagnose(name, attempts, args.trace_home)
        except (ValueError, KeyError, OSError, subprocess.CalledProcessError) as exc:
            parser.error(f"{name}: {exc}")
    args.out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
