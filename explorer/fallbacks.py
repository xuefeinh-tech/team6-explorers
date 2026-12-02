"""Temporary stand-ins for Parts 1-3.

The integration layer uses these ONLY when a teammate's module
(explorer/data.py, explorer/routing.py, explorer/recommender.py)
does not exist yet, so the app runs end to end from day one.
Each function has exactly the signature the real module must provide.
"""
from __future__ import annotations

import heapq
import math
import time
from pathlib import Path

import pandas as pd

from .contracts import ATTRACTION_COLUMNS

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DETOUR_FACTOR = 1.3  # straight-line distance -> rough street distance


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6_371_000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


# ---------------- Part 1 stand-ins (data) ----------------

def load_attractions() -> pd.DataFrame:
    df = pd.read_csv(DATA_DIR / "attractions_sample.csv")
    return df[ATTRACTION_COLUMNS]


def load_graph(mode: str = "walk"):
    """No road network yet: returning None makes routing use straight lines."""
    return None


# ---------------- Part 2 stand-ins (routing) ----------------

def nearest_node(G, lat: float, lon: float):
    return min(G.nodes, key=lambda n: haversine_m(lat, lon, G.nodes[n]["y"], G.nodes[n]["x"]))


def shortest_path(G, source, target, method: str = "astar"):
    """Plain Dijkstra / A* over edge attribute 'length' (metres)."""
    t0 = time.perf_counter()
    ty, tx = G.nodes[target]["y"], G.nodes[target]["x"]

    def h(n):
        if method != "astar":
            return 0.0
        return haversine_m(G.nodes[n]["y"], G.nodes[n]["x"], ty, tx)

    dist = {source: 0.0}
    prev = {}
    heap = [(h(source), 0.0, source)]
    visited = set()
    while heap:
        _, d, u = heapq.heappop(heap)
        if u in visited:
            continue
        visited.add(u)
        if u == target:
            break
        for v, edata in G[u].items():
            # MultiDiGraph (OSMnx) stores {key: attrs}; DiGraph stores attrs directly.
            w = min(e["length"] for e in edata.values()) if "length" not in edata else edata["length"]
            nd = d + w
            if nd < dist.get(v, math.inf):
                dist[v], prev[v] = nd, u
                heapq.heappush(heap, (nd + h(v), nd, v))
    if target not in dist:
        raise ValueError("no path between nodes")
    path = [target]
    while path[-1] != source:
        path.append(prev[path[-1]])
    path.reverse()
    stats = {"nodes_visited": len(visited), "runtime_ms": (time.perf_counter() - t0) * 1000}
    return path, dist[target], stats


# ---------------- Part 3 stand-ins (recommender) ----------------

def score_attractions(df: pd.DataFrame, interests: list[str], start_lat: float, start_lon: float) -> pd.DataFrame:
    """score = rating + 2 if category matches - 0.5 per km from start."""
    out = df.copy()
    km = out.apply(lambda r: haversine_m(start_lat, start_lon, r.lat, r.lon) / 1000, axis=1)
    match = out["category"].isin(interests).astype(float) * 2 if interests else 0.0
    out["score"] = out["rating"] + match - 0.5 * km
    return out.sort_values("score", ascending=False).reset_index(drop=True)


def plan_order(names: list[str], travel_min, visit_min: dict, start: str, budget_min: float) -> list[str]:
    """Greedy nearest-neighbour: keep adding the closest stop that still fits the budget."""
    order, cur, used = [], start, 0.0
    remaining = list(names)
    while remaining:
        nxt = min(remaining, key=lambda n: travel_min(cur, n))
        cost = travel_min(cur, nxt) + visit_min[nxt]
        if used + cost > budget_min:
            remaining.remove(nxt)
            continue
        order.append(nxt)
        used += cost
        cur = nxt
        remaining.remove(nxt)
    return order
