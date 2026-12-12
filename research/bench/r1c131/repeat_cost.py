"""TRAFFIC T2. Run repeat_cost.py GRAPH WHEEL > raw.jsonl."""

import gc
import hashlib
import json
import math
import os
import platform
import sys
import tracemalloc
from collections import OrderedDict
from importlib.metadata import version
from pathlib import Path
from statistics import median

from codemap.model import Graph, Node
from codemap.query import Query
from codemap.serve.pack import build_pack
from codemap.store import load

from compare_pack import ANCHOR, GRAPH_SHA
from profile_rank_pack import BUDGET, EDGE_TYPES, input_keys, measure


def emit(phase, **row):
    print(json.dumps(dict(phase=phase, **row), sort_keys=True), flush=True)


class RankQuery(Query):
    """One snapshot and projection policy per LRU. Never store the projection."""

    def __init__(self, graph, *, root=None, edge_types=EDGE_TYPES, capacity=32):
        super().__init__(graph)
        self.policy = root, frozenset(edge_types)
        self.capacity = capacity
        self.cache = OrderedDict()
        self.hits = self.misses = 0

    def _rank_graph(self, edge_types=EDGE_TYPES, root=None):
        if (root, frozenset(edge_types)) != self.policy:
            raise ValueError("different rank policy requires a separate Query")
        return super()._rank_graph(edge_types, root)

    def _rank_on(self, g, seed_ids, direction):
        key = direction, frozenset(seed_ids)
        if key in self.cache:
            self.hits += 1
            self.cache.move_to_end(key)
        else:
            self.misses += 1
            self.cache[key] = super()._rank_on(g, seed_ids, direction)
            if len(self.cache) > self.capacity:
                self.cache.popitem(last=False)
        return self.cache[key].copy()


def controls(graph, keys):
    plain = Query(graph)
    missing = "r1c131_missing"

    def check(q, name, outcome, **args):
        before = q.hits, q.misses
        expected = build_pack(plain, **args)
        result = build_pack(q, **args)
        assert result == expected, name
        assert (result.get("status") == "refused") == (outcome == "refused"), name
        delta = q.hits - before[0], q.misses - before[1]
        assert delta == (int(outcome == "hit"), int(outcome == "miss")), name
        emit("control", case=name, outcome=outcome, equal=True, hits=delta[0], misses=delta[1])
        return result

    q = RankQuery(graph)
    check(q, "global", "miss", budget=BUDGET)
    check(q, "global_repeat", "hit", budget=1200)
    check(q, "unknown", "refused", budget=BUDGET, seeds=(missing,))
    result = check(q, "both", "miss", budget=BUDGET, **keys[0])
    result["items"][0].clear()
    check(q, "pack_mutation", "hit", budget=BUDGET, **keys[0])
    check(q, "resolved_ids", "hit", budget=1200, seeds=(ANCHOR, ANCHOR, missing))
    check(q, "uses", "miss", budget=BUDGET, seeds=(ANCHOR,), direction="uses")
    assert set(q.cache) == {("uses", frozenset()), ("uses", frozenset([ANCHOR])),
                            ("both", frozenset([ANCHOR]))}

    for root in ("core", "testing"):
        scoped = RankQuery(graph, root=root)
        check(scoped, root, "miss" if root == "core" else "refused",
              root=root, budget=BUDGET, **keys[0])
        check(scoped, root + "_global", "miss", root=root, budget=BUDGET)
        check(scoped, root + "_repeat", "hit", root=root, budget=1200)

    policy = dict(root="core", edge_types=("calls",))
    calls = RankQuery(graph, **policy)
    expected = plain.rank(**policy)
    scores = calls.rank(**policy)
    assert scores == expected and scores
    scores.clear()
    assert calls.rank(**policy) == expected
    calls.rank(**policy).clear()
    assert calls.rank(**policy) == expected and (calls.hits, calls.misses) == (3, 1)
    emit("control", case="edge_policy_and_score_mutation", equal=True, hits=3, misses=1)

    snapshot = Graph.from_dict(graph.to_dict())
    marker = "r1c131_snapshot_marker"
    snapshot.add_node(Node(id=marker, kind="function"))
    fresh = RankQuery(snapshot)
    changed = fresh.rank()
    assert changed == Query(snapshot).rank() and marker in changed and marker not in q.rank()
    assert (fresh.hits, fresh.misses) == (0, 1)
    emit("control", case="changed_graph", equal=True, hits=0, misses=1)

    small = RankQuery(graph, capacity=2)
    for i, index in enumerate((0, 1, 0, 2, 0, 1)):
        check(small, f"eviction_{i}", "hit" if i in (2, 4) else "miss",
              budget=BUDGET, **keys[index])
        assert len(small.cache) <= 2


def series(graph, strategy, requests):
    cached = strategy == "rank"
    q = RankQuery(graph) if cached else Query(graph)
    answers, rows = [], []
    gc.collect()
    for key, args, repeated in requests:
        hits, misses = (q.hits, q.misses) if cached else (0, 0)
        result, row = measure(lambda: build_pack(q, **args))
        assert "error" not in result and result["items"], key
        if cached:
            hits, misses = q.hits - hits, q.misses - misses
            assert (hits, misses) == (int(repeated), int(not repeated)), key
        answers.append(result)
        rows.append(dict(strategy=strategy, key=key, budget=args["budget"],
                         direction=args.get("direction"), hits=hits, misses=misses, **row))
    return answers, rows


def summary(rows):
    times = sorted(row["wall_ms"] for row in rows)
    return dict(median_ms=median(times), p95_ms=times[math.ceil(.95 * len(times)) - 1],
                hits=sum(row["hits"] for row in rows), misses=sum(row["misses"] for row in rows))


def paired(graph, requests, reverse):
    order = ("rank", "uncached") if reverse else ("uncached", "rank")
    first, a = series(graph, order[0], requests)
    second, b = series(graph, order[1], requests)
    assert first == second, "full pack mismatch"
    return {order[0]: a, order[1]: b}


def timings(graph, keys):
    # Warm both paths (including a hit) on disposable queries.
    paired(graph, [("global", dict(budget=BUDGET), False),
                   (0, dict(keys[0], budget=BUDGET), False),
                   (0, dict(keys[0], budget=1200), True),
                   (1, dict(keys[1], budget=BUDGET), False)], False)
    for distinct in (24, 12, 3, 1):
        requests = []
        for i in range(24):
            reuse, key = divmod(i, distinct)
            budget = (1200, BUDGET)[(key + reuse) % 2]
            requests.append((key, dict(keys[key], budget=budget), reuse > 0))
        for run in (1, 2):
            groups = paired(graph, requests, run == 2)
            for position, (strategy, rows) in enumerate(groups.items(), 1):
                meta = dict(distinct=distinct, pass_no=run, position=position)
                for i, row in enumerate(rows, 1):
                    emit("stream", i=i, **meta, **row)
                emit("stream_summary", strategy=strategy, **meta, **summary(rows))

    cold = {"uncached": [], "rank": []}
    for i, args in enumerate([{}, *keys[:11]], 1):
        request = ("global" if i == 1 else i - 2, dict(args, budget=BUDGET), False)
        groups = paired(graph, [request], i % 2 == 0)
        for position, (strategy, rows) in enumerate(groups.items(), 1):
            emit("cold", i=i, position=position, **rows[0])
            cold[strategy].extend(rows)
    for strategy, rows in cold.items():
        emit("cold_summary", strategy=strategy, **summary(rows))


def memory(graph, keys):
    q = RankQuery(graph)
    # Resolve before tracing. Only the LRU contents should survive collection.
    projection = q._rank_graph()
    inputs = [(set(q._seed_resolution_on(projection, k["seeds"])["ids"]), k["direction"])
              for k in keys]
    gc.collect()
    tracemalloc.start()
    try:
        for i, (ids, direction) in enumerate(inputs, 1):
            q._rank_on(projection, ids, direction)
            if i in (1, 8, 32):
                assert len(q.cache) == q.misses == i and q.hits == 0
                gc.collect()
                retained = tracemalloc.get_traced_memory()[0]
                emit("memory", strategy="rank", entries=i, retained_bytes=retained)
    finally:
        tracemalloc.stop()


def main(graph_path, wheel):
    packages = {name: version(name) for name in ("codmap", "networkx", "mcp", "griffe", "jedi")}
    affinity = sorted(os.sched_getaffinity(0))
    sha = hashlib.sha256(graph_path.read_bytes()).hexdigest()
    assert sha == GRAPH_SHA and packages["codmap"] == "0.0.55"
    assert sys.version_info[:2] == (3, 12) and len(affinity) <= 2
    assert not tracemalloc.is_tracing()
    emit("host", python=platform.python_version(), kernel=platform.release(), affinity=affinity,
         packages=packages, graph_sha256=sha, wheel_sha256=hashlib.sha256(wheel.read_bytes()).hexdigest(),
         load=os.getloadavg(), project="pytest", tier="deep")
    graph = load(graph_path)
    keys = input_keys(graph, ANCHOR)
    controls(graph, keys)
    timings(graph, keys)
    memory(graph, keys)
    emit("end", complete=True, load=os.getloadavg())


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 3:
        sys.exit("usage: python repeat_cost.py GRAPH WHEEL (assertions required)")
    main(Path(sys.argv[1]), Path(sys.argv[2]))
