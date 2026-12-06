"""Part 4: glue that turns user input into an Itinerary.

Loads each teammate's module if it exists, otherwise its stand-in from
fallbacks.py, and records which one was used so the UI can show it.
"""
from __future__ import annotations

import importlib
from types import SimpleNamespace

from . import fallbacks
from .contracts import SPEED_M_PER_MIN, Itinerary, Leg, Stop

# module name -> functions it must provide
REQUIRED = {
    "data": ["load_attractions", "load_graph"],
    "routing": ["nearest_node", "shortest_path"],
    "recommender": ["score_attractions", "plan_order"],
}


def load_modules():
    """Return (namespace of functions, {part: 'teammate' | 'fallback'})."""
    funcs, source = {}, {}
    for part, names in REQUIRED.items():
        try:
            mod = importlib.import_module(f"explorer.{part}")
        except ModuleNotFoundError as e:
            # Only fall back when the module itself is missing; errors inside a
            # teammate's code should surface, not be hidden.
            if e.name != f"explorer.{part}":
                raise
            mod = None
        if mod is not None and all(hasattr(mod, n) for n in names):
            source[part] = "teammate"
            for n in names:
                funcs[n] = getattr(mod, n)
        else:
            source[part] = "fallback"
            for n in names:
                funcs[n] = getattr(fallbacks, n)
    return SimpleNamespace(**funcs), source


class Router:
    """Travel distance/time between named points, cached.

    Uses the road graph + shortest_path when a graph exists,
    otherwise straight-line distance x DETOUR_FACTOR.
    """

    def __init__(self, api, graph, points: dict, mode: str, method: str):
        self.api, self.G, self.points = api, graph, points
        self.speed = SPEED_M_PER_MIN[mode]
        self.method = method
        self._cache: dict = {}
        self._node: dict = {}
        self.stats = {"queries": 0, "nodes_visited": 0, "runtime_ms": 0.0}

    def _node_of(self, name):
        if name not in self._node:
            lat, lon = self.points[name]
            self._node[name] = self.api.nearest_node(self.G, lat, lon)
        return self._node[name]

    def route(self, a: str, b: str):
        """-> (distance_m, [(lat, lon), ...])"""
        key = (a, b)
        if key in self._cache:
            return self._cache[key]
        if a == b:
            res = (0.0, [self.points[a]])
        elif self.G is None:
            (la, oa), (lb, ob) = self.points[a], self.points[b]
            res = (fallbacks.haversine_m(la, oa, lb, ob) * fallbacks.DETOUR_FACTOR, [self.points[a], self.points[b]])
        else:
            path, dist, st = self.api.shortest_path(self.G, self._node_of(a), self._node_of(b), method=self.method)
            self.stats["queries"] += 1
            self.stats["nodes_visited"] += st.get("nodes_visited", 0)
            self.stats["runtime_ms"] += st.get("runtime_ms", 0.0)
            coords = [(self.G.nodes[n]["y"], self.G.nodes[n]["x"]) for n in path]
            res = (dist, [self.points[a], *coords, self.points[b]])
        self._cache[key] = res
        return res

    def minutes(self, a: str, b: str) -> float:
        return self.route(a, b)[0] / self.speed


_graph_cache: dict = {}


def plan_trip(
    interests: list[str],
    budget_min: float,
    start: tuple[str, float, float],
    mode: str = "walk",
    method: str = "astar",
    max_candidates: int = 8,
    return_to_start: bool = False,
) -> Itinerary:
    api, source = load_modules()
    start_name, start_lat, start_lon = start

    df = api.load_attractions()
    scored = api.score_attractions(df, interests, start_lat, start_lon)
    scored = scored[scored["name"] != start_name]
    # Interests act as a filter: only places in the chosen categories are
    # candidates. With no interests chosen, every category is allowed.
    wanted = {i.strip().lower() for i in interests}
    if wanted:
        scored = scored[scored["category"].astype(str).str.strip().str.lower().isin(wanted)]
    cand = scored.head(max_candidates)

    if mode not in _graph_cache:
        _graph_cache[mode] = api.load_graph(mode)
    G = _graph_cache[mode]

    points = {start_name: (start_lat, start_lon)}
    points.update({r.name: (r.lat, r.lon) for r in cand.itertuples(index=False)})
    router = Router(api, G, points, mode, method)

    visit = dict(zip(cand["name"], cand["visit_min"]))
    names = list(cand["name"])
    order = api.plan_order(names, router.minutes, visit, start_name, budget_min)
    if return_to_start:
        # drop stops from the end until the walk back also fits
        while order and _total(router, visit, start_name, order, True) > budget_min:
            order.pop()

    itin = Itinerary(start_name, start_lat, start_lon)
    rows = cand.set_index("name")
    t, prev = 0.0, start_name
    for name in order:
        dist, coords = router.route(prev, name)
        mins = dist / router.speed
        itin.legs.append(Leg(prev, name, dist, mins, coords))
        t += mins
        r = rows.loc[name]
        itin.stops.append(Stop(name, r.category, float(r.rating), float(r.lat), float(r.lon),
                               int(r.visit_min), arrive_min=t, depart_min=t + int(r.visit_min)))
        t += int(r.visit_min)
        itin.total_distance_m += dist
        prev = name
    if return_to_start and order:
        dist, coords = router.route(prev, start_name)
        itin.legs.append(Leg(prev, start_name, dist, dist / router.speed, coords))
        t += dist / router.speed
        itin.total_distance_m += dist

    itin.total_min = t
    itin.routing_stats = {**router.stats, "method": method, "road_graph": G is not None}
    for part, src in source.items():
        if src == "fallback":
            itin.notes.append(f"Using placeholder for '{part}' (explorer/{part}.py not found yet).")
    if G is None:
        itin.notes.append("No road network loaded: distances are straight-line x 1.3.")
    if wanted and cand.empty:
        itin.notes.append("No attractions match the selected interests.")
    elif not order:
        itin.notes.append("No attraction fits this time budget. Try more time or a faster travel mode.")
    return itin


def _total(router, visit, start, order, back):
    t, prev = 0.0, start
    for n in order:
        t += router.minutes(prev, n) + visit[n]
        prev = n
    return t + (router.minutes(prev, start) if back else 0)


def fmt_clock(start_hhmm: str, minutes: float) -> str:
    h, m = map(int, start_hhmm.split(":"))
    total = h * 60 + m + round(minutes)
    return f"{(total // 60) % 24:02d}:{total % 60:02d}"
