"""Score graph sets against the native baseline, including query coverage."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path


def keyed(items, kind):
    result = {}
    for item in items:
        # G3's unit is the named type. The original items still retain pointer-only evidence.
        item = {key: value for key, value in item.items() if key != "pointer_only"}
        if kind in {"callers", "implementations"}:
            item = {key: {k: v for k, v in value.items() if k != "column"}
                    for key, value in item.items()}
        result[json.dumps(item, sort_keys=True)] = item
    return result


def same_name(item, expected):
    def namesake(a, b):
        return a and b and a != b and a.get("name") == b.get("name")

    for other in expected:
        if namesake(item.get("symbol"), other.get("symbol")):
            return True
    return False


def ratio(a, b):
    return a / b if b else None


def score(native, candidate):
    if (native["config"], native["queries"]) != (candidate["config"], candidate["queries"]):
        raise ValueError("configuration and query manifests must match")
    queries = {}
    groups = defaultdict(list)
    for q in native["queries"]:
        qid, kind = q["id"], q["kind"]
        truth = native["answers"][qid]
        observed = candidate["answers"].get(qid, {"status": "missing", "reason": "no query record", "items": []})
        expected, actual = keyed(truth["items"], kind), keyed(observed["items"], kind)
        details = {
            "kind": kind, "scope": q["scope"], "dispatch": truth.get("dispatch"),
            "status": observed["status"], "reason": observed.get("reason"),
            "native_status": truth["status"], "native_reason": truth.get("reason"),
            "excluded_rows": len(observed.get("excluded", [])),
            "returned_items": len(actual),
        }
        groups["all"].append(details)
        group = [kind, q["scope"]]
        if truth.get("dispatch"):
            group.append(truth["dispatch"])
        groups["/".join(group)].append(details)
        queries[qid] = details
        if truth["status"] != "ok":
            continue
        details["expected_items"] = len(expected)
        if observed["status"] != "ok":
            continue
        tp = len(expected.keys() & actual.keys())
        extras = [actual[key] for key in sorted(actual.keys() - expected.keys())]
        omissions = [expected[key] for key in sorted(expected.keys() - actual.keys())]
        details.update(
            tp=tp, fp=len(extras), fn=len(omissions), exact=not extras and not omissions,
            precision=ratio(tp, len(actual)), recall=ratio(tp, len(expected)),
            extra=extras, omitted=omissions,
            same_name_extras=[item for item in extras if same_name(item, expected.values())],
        )
    summaries = {}
    for group, records in groups.items():
        scored = [record for record in records if "tp" in record]
        tp, fp, fn = (sum(record[key] for record in scored) for key in ("tp", "fp", "fn"))
        truth_items = sum(record.get("expected_items", 0) for record in records)
        exact = sum(record["exact"] for record in scored)
        summaries[group] = {
            "queries": len(records),
            "native_ok_queries": sum(record["native_status"] == "ok" for record in records),
            "native_statuses": dict(Counter(record["native_status"] for record in records)),
            "statuses": dict(Counter(record["status"] for record in records)),
            "answered_queries": sum(record["status"] == "ok" for record in records),
            "scored_queries": len(scored),
            "exact_queries": exact,
            "empty_answer_queries": sum(record["status"] == "ok" and not record["returned_items"]
                                        for record in records),
            "same_name_extras": sum(len(record["same_name_extras"]) for record in scored),
            "answer_coverage": ratio(len(scored), len(records)),
            "exact_coverage": ratio(exact, len(records)),
            "tp": tp, "fp": fp, "fn": fn,
            "native_expected_items": truth_items,
            "unanswered_expected_items": truth_items - tp - fn,
            "precision_answered": ratio(tp, tp + fp),
            "recall_answered": ratio(tp, tp + fn),
            "recall_end_to_end": ratio(tp, truth_items),
        }
    return {"tool": candidate["tool"], "version": candidate.get("version"),
            "config": native["config"], "groups": summaries, "queries": queries}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("native", type=Path)
    parser.add_argument("candidate", type=Path)
    args = parser.parse_args()
    native = json.loads(args.native.read_text())
    candidate = json.loads(args.candidate.read_text())
    print(json.dumps(score(native, candidate), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
