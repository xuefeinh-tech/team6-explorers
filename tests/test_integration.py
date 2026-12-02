import networkx as nx
import pytest

from explorer import fallbacks, integration
from explorer.contracts import ATTRACTION_COLUMNS

START = ("New Haven Green", 41.3083, -72.9255)


def grid_graph():
    """Small street grid around downtown New Haven, OSMnx-style attributes."""
    G = nx.MultiDiGraph()
    lats = [41.29 + 0.004 * i for i in range(10)]
    lons = [-72.95 + 0.005 * j for j in range(10)]
    for i, la in enumerate(lats):
        for j, lo in enumerate(lons):
            G.add_node((i, j), y=la, x=lo)
    for i in range(10):
        for j in range(10):
            for di, dj in ((1, 0), (0, 1)):
                a, b = (i, j), (i + di, j + dj)
                if b in G:
                    d = fallbacks.haversine_m(G.nodes[a]["y"], G.nodes[a]["x"], G.nodes[b]["y"], G.nodes[b]["x"])
                    G.add_edge(a, b, length=d)
                    G.add_edge(b, a, length=d)
    return G


def test_sample_data_has_contract_columns():
    df = fallbacks.load_attractions()
    assert list(df.columns) == ATTRACTION_COLUMNS
    assert len(df) > 10


def test_plan_trip_respects_budget():
    for hours in (1, 3, 6):
        itin = integration.plan_trip(["art", "food"], hours * 60, START)
        assert itin.total_min <= hours * 60 + 1e-6
        assert len(itin.legs) == len(itin.stops)


def test_return_to_start_fits_budget():
    itin = integration.plan_trip(["history"], 180, START, return_to_start=True)
    assert itin.total_min <= 180 + 1e-6
    if itin.stops:
        assert itin.legs[-1].to_name == START[0]


def test_tiny_budget_gives_helpful_note():
    itin = integration.plan_trip(["art"], 5, START)
    assert itin.stops == []
    assert any("time budget" in n for n in itin.notes)


def test_timeline_is_consistent():
    itin = integration.plan_trip(["art", "history"], 300, START)
    t = 0.0
    for leg, stop in zip(itin.legs, itin.stops):
        t += leg.travel_min
        assert stop.arrive_min == pytest.approx(t)
        t += stop.visit_min
        assert stop.depart_min == pytest.approx(t)


@pytest.mark.parametrize("method", ["astar", "dijkstra"])
def test_fallback_shortest_path_matches_networkx(method):
    G = grid_graph()
    path, dist, stats = fallbacks.shortest_path(G, (0, 0), (9, 7), method=method)
    expected = nx.shortest_path_length(G, (0, 0), (9, 7), weight="length")
    assert dist == pytest.approx(expected)
    assert path[0] == (0, 0) and path[-1] == (9, 7)
    assert stats["nodes_visited"] > 0


def test_astar_visits_fewer_nodes_than_dijkstra():
    G = grid_graph()
    *_, sa = fallbacks.shortest_path(G, (0, 0), (9, 9), "astar")
    *_, sd = fallbacks.shortest_path(G, (0, 0), (9, 9), "dijkstra")
    assert sa["nodes_visited"] <= sd["nodes_visited"]


def test_plan_trip_with_road_graph(monkeypatch):
    G = grid_graph()
    monkeypatch.setattr(fallbacks, "load_graph", lambda mode="walk": G)
    integration._graph_cache.clear()
    itin = integration.plan_trip(["art", "food"], 240, START)
    integration._graph_cache.clear()
    assert itin.routing_stats["road_graph"] is True
    assert itin.routing_stats["queries"] > 0
    assert all(len(leg.coords) >= 2 for leg in itin.legs)


def test_fmt_clock():
    assert integration.fmt_clock("10:00", 95) == "11:35"
    assert integration.fmt_clock("23:30", 45) == "00:15"
