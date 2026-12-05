# Unit tests for Part 2 (explorer/routing.py) and Part 3 (explorer/recommender.py).
from __future__ import annotations

import pandas as pd
import pytest

from explorer.recommender import plan_order, score_attractions
from explorer.routing import nearest_node, shortest_path, verify_against_networkx


# Minimal NetworkX-compatible graph for testing without external graph files.
class _FakeGraph:
    def __init__(self, nodes: dict, adj: dict):
        self.nodes = nodes
        self._adj = adj

    def __getitem__(self, u):
        return self._adj[u]


# Build a small New Haven-like graph with MultiDiGraph parallel edges and a disconnected node.
def _make_sample_graph() -> _FakeGraph:
    nodes = {
        1: {"y": 41.3080, "x": -72.9300},  # Start (west)
        2: {"y": 41.3080, "x": -72.9250},  # Middle
        3: {"y": 41.3080, "x": -72.9200},  # Target (east)
        4: {"y": 41.3120, "x": -72.9350},  # Decoy (northwest, away from target)
        99: {"y": 41.3200, "x": -72.9100}, # Disconnected island node
    }
    adj = {
        # Node 1 -> 2 has two parallel edges (MultiDiGraph style); shortest is 420m.
        1: {
            2: {0: {"length": 600.0}, 1: {"length": 420.0}},
            4: {0: {"length": 300.0}},
        },
        2: {3: {0: {"length": 420.0}}},
        3: {},
        4: {1: {0: {"length": 300.0}}},
        99: {},
    }
    return _FakeGraph(nodes, adj)


# ---------------- Part 2: explorer/routing.py ----------------


def test_nearest_node_finds_closest_and_rejects_empty():
    G = _make_sample_graph()
    assert nearest_node(G, 41.3081, -72.9299) == 1
    assert nearest_node(G, 41.3079, -72.9201) == 3

    empty = _FakeGraph({}, {})
    with pytest.raises(ValueError):
        nearest_node(empty, 41.3080, -72.9250)


@pytest.mark.parametrize("method", ["dijkstra", "astar"])
def test_shortest_path_picks_shorter_parallel_edge(method):
    G = _make_sample_graph()
    path, dist, stats = shortest_path(G, 1, 3, method=method)

    assert path == [1, 2, 3]
    assert dist == pytest.approx(840.0)
    assert isinstance(stats["nodes_visited"], int)
    assert stats["nodes_visited"] >= 3
    assert stats["runtime_ms"] >= 0.0


def test_astar_visits_no_more_nodes_than_dijkstra():
    G = _make_sample_graph()
    _, d_dist, d_stats = shortest_path(G, 1, 3, method="dijkstra")
    _, a_dist, a_stats = shortest_path(G, 1, 3, method="astar")

    assert d_dist == pytest.approx(a_dist)
    # Dijkstra expands decoy node 4 (300m < 420m); A* steers toward node 3.
    assert a_stats["nodes_visited"] <= d_stats["nodes_visited"]


def test_shortest_path_same_source_and_target():
    G = _make_sample_graph()
    path, dist, stats = shortest_path(G, 1, 1, method="astar")
    assert path == [1]
    assert dist == 0.0
    assert stats["nodes_visited"] == 1


def test_shortest_path_disconnected_and_invalid_inputs():
    G = _make_sample_graph()

    with pytest.raises(ValueError, match="No path"):
        shortest_path(G, 1, 99, method="astar")

    with pytest.raises(ValueError, match="Unknown routing method"):
        shortest_path(G, 1, 3, method="bellman_ford")

    with pytest.raises(ValueError):
        shortest_path(G, 999, 3, method="dijkstra")


def test_verify_against_networkx_if_installed():
    nx = pytest.importorskip("networkx")
    G = nx.MultiDiGraph()
    G.add_node(1, y=41.3080, x=-72.9300)
    G.add_node(2, y=41.3080, x=-72.9250)
    G.add_node(3, y=41.3080, x=-72.9200)
    G.add_edge(1, 2, length=420.0)
    G.add_edge(2, 3, length=420.0)
    G.add_edge(1, 3, length=1000.0)

    report = verify_against_networkx(G, 1, 3)
    assert report["passed"] is True
    assert report["nx_distance_m"] == pytest.approx(840.0)


# ---------------- Part 3: explorer/recommender.py ----------------


def test_score_attractions_prioritizes_interest_and_distance():
    df = pd.DataFrame(
        [
            {"name": "Near Art", "category": "art", "rating": 4.5, "lat": 41.3083, "lon": -72.9280, "visit_min": 60},
            {"name": "Far Art", "category": "art", "rating": 4.5, "lat": 41.3500, "lon": -72.9280, "visit_min": 60},
            {"name": "Near History", "category": "history", "rating": 4.8, "lat": 41.3083, "lon": -72.9280, "visit_min": 30},
        ]
    )

    scored = score_attractions(df, interests=["ART"], start_lat=41.3083, start_lon=-72.9280)
    assert list(scored["name"]) == ["Near Art", "Near History", "Far Art"]
    assert list(scored.index) == [0, 1, 2]


def test_score_attractions_handles_empty_df_and_no_interests():
    empty = pd.DataFrame(columns=["name", "category", "rating", "lat", "lon", "visit_min"])
    res_empty = score_attractions(empty, ["art"], 41.3083, -72.9280)
    assert res_empty.empty
    assert "score" in res_empty.columns

    df = pd.DataFrame(
        [
            {"name": "Low", "category": "art", "rating": 4.0, "lat": 41.3083, "lon": -72.9280, "visit_min": 30},
            {"name": "High", "category": "food", "rating": 4.9, "lat": 41.3083, "lon": -72.9280, "visit_min": 30},
        ]
    )
    res_none = score_attractions(df, [], 41.3083, -72.9280)
    assert list(res_none["name"]) == ["High", "Low"]


def test_plan_order_short_or_zero_budget_returns_empty():
    visit = {"A": 45, "B": 60}
    travel = lambda a, b: 10.0 if a != b else 0.0

    # Even the shortest stop requires 10 + 45 = 55 min.
    assert plan_order(["A", "B"], travel, visit, start="Start", budget_min=30.0) == []
    assert plan_order(["A", "B"], travel, visit, start="Start", budget_min=0.0) == []
    assert plan_order([], travel, visit, start="Start", budget_min=120.0) == []


def test_plan_order_respects_budget_and_improves_with_two_opt():
    # Positions on a 1D line:
    # Nearest-Neighbor visits Start(0) -> A(1.0) -> B(-1.5) -> C(10.0) = 15.0 min travel.
    # 2-opt swaps [A, B] -> Start(0) -> B(-1.5) -> A(1.0) -> C(10.0) = 13.0 min travel.
    pos = {"Start": 0.0, "A": 1.0, "B": -1.5, "C": 10.0}
    visit = {"A": 10, "B": 10, "C": 10}
    travel = lambda a, b: abs(pos[a] - pos[b])

    order = plan_order(["A", "B", "C"], travel, visit, start="Start", budget_min=60.0)
    assert order == ["B", "A", "C"]

    total_time = (
        travel("Start", order[0])
        + sum(travel(u, v) for u, v in zip(order, order[1:]))
        + sum(visit[s] for s in order)
    )
    assert total_time == pytest.approx(43.0)
    assert total_time <= 60.0