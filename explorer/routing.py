#Part 2: Shortest-path routing on the road network (explorer/routing.py).

#Implements:
#- nearest_node(G, lat, lon): snaps a GPS coordinate to the closest graph node.
#- shortest_path(G, source, target, method="astar"): custom Dijkstra and A*
#  using Python's built-in heapq priority queue.
#- verify_against_networkx(G, source, target): checks our custom paths and
#  distances against NetworkX.
#- benchmark_routing(G, ...): compares Dijkstra vs. A* (nodes visited and
#  runtime) and saves a matplotlib bar chart for presentations.

from __future__ import annotations

from ast import If, Return
import heapq
import math
import random
import time


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Return the straight-line great-circle distance in metres between two points."""
    earth_radius_m = 6_371_000.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lam = math.radians(lon2 - lon1)

    a = (
        math.sin(d_phi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lam / 2) ** 2
    )
    return 2.0 * earth_radius_m * math.asin(math.sqrt(a))


def _edge_length(edge_data: dict) -> float:
    #Extract the shortest 'length' (in metres) from a NetworkX edge dictionary.

    #OSMnx graphs are MultiDiGraphs, where G[u][v] maps edge_key -> {attrs}.
    #Standard DiGraphs/Graphs store {attrs} directly in G[u][v].
    
    if "length" in edge_data:
        return float(edge_data["length"])

    lengths = [float(attrs["length"]) for attrs in edge_data.values() if "length" in attrs]
    if not lengths:
        raise ValueError("Edge is missing required 'length' attribute.")
    return min(lengths)


def nearest_node(G, lat: float, lon: float):
    #Return the node ID in G closest to (lat, lon) using Haversine distance.
    if not G.nodes:
        raise ValueError("Graph has no nodes.")

    return min(
        G.nodes,
        key=lambda node: haversine_m(lat, lon, G.nodes[node]["y"], G.nodes[node]["x"]),
    )


def shortest_path(G, source, target, method: str = "astar") -> tuple[list, float, dict]:
    #Find the shortest path from source to target using Dijkstra or A*.

    
    #Parameters
    #----------
    #G : networkx.Graph | networkx.DiGraph | networkx.MultiDiGraph
    #    Road network where nodes have 'y' (lat), 'x' (lon) and edges have 'length' (m).
    #source : hashable
    #    Starting node ID in G.
    #target : hashable
    #    Destination node ID in G.
    #method : str
    #    "astar" (uses Haversine heuristic) or "dijkstra" (zero heuristic).

    #Returns
    #-------
    #tuple[list, float, dict]
    #    (path_nodes, distance_m, stats) where stats has 'nodes_visited' and 'runtime_ms'.
    
    if method not in ("astar", "dijkstra"):
        raise ValueError(f"Unknown routing method {method!r}. Expected 'astar' or 'dijkstra'.")
    if source not in G.nodes:
        raise ValueError(f"Source node {source!r} is not in the graph.")
    if target not in G.nodes:
        raise ValueError(f"Target node {target!r} is not in the graph.")

    t_start = time.perf_counter()

    target_lat = G.nodes[target]["y"]
    target_lon = G.nodes[target]["x"]

    def heuristic(node) -> float:
        # Dijkstra is A* with a heuristic of 0; A* uses straight-line distance
        # to the target, which never overestimates road distance (admissible).
        if method != "astar":
            return 0.0
        return haversine_m(G.nodes[node]["y"], G.nodes[node]["x"], target_lat, target_lon)

    # dist[n] stores the best known distance (g-score) from source to node n.
    dist = {source: 0.0}
    # prev[n] records the predecessor of n on the shortest path.
    prev = {}
    # Priority queue entries: (f_score = g_score + h, g_score, node_id).
    heap = [(heuristic(source), 0.0, source)]
    visited = set()

    while heap:
        _, current_dist, u = heapq.heappop(heap)

        # Skip stale queue entries for nodes we have already finalized.
        if u in visited:
            continue
        visited.add(u)

        if u == target:
            break

        for v, edge_data in G[u].items():
            if v in visited:
                continue
            weight = _edge_length(edge_data)
            new_dist = current_dist + weight
            if new_dist < dist.get(v, math.inf):
                dist[v] = new_dist
                prev[v] = u
                f_score = new_dist + heuristic(v)
                heapq.heappush(heap, (f_score, new_dist, v))

    if target not in dist:
        raise ValueError(f"No path between {source!r} and {target!r}.")

    # Reconstruct the path from target back to source, then reverse it.
    path = [target]
    while path[-1] != source:
        path.append(prev[path[-1]])
    path.reverse()

    runtime_ms = (time.perf_counter() - t_start) * 1000.0
    stats = {
        "nodes_visited": len(visited),
        "runtime_ms": runtime_ms,
    }
    return path, dist[target], stats


def _sum_path_distance(G, path: list) -> float:
    """Sum edge lengths along a node path to verify its total distance."""
    total = 0.0
    for u, v in zip(path, path[1:]):
        total += _edge_length(G[u][v])
    return total


def verify_against_networkx(G, source, target, tol: float = 1e-6) -> dict:
    #Verify custom Dijkstra and A* results against NetworkX's shortest_path.

    #Returns a dictionary summarizing distances, path validity, and pass/fail status.
    
    import networkx as nx

    nx_path = nx.shortest_path(G, source, target, weight="length")
    nx_dist = float(nx.shortest_path_length(G, source, target, weight="length"))

    d_path, d_dist, d_stats = shortest_path(G, source, target, method="dijkstra")
    a_path, a_dist, a_stats = shortest_path(G, source, target, method="astar")

    d_valid = (
        d_path[0] == source
        and d_path[-1] == target
        and math.isclose(_sum_path_distance(G, d_path), d_dist, rel_tol=0.0, abs_tol=tol)
        and math.isclose(d_dist, nx_dist, rel_tol=0.0, abs_tol=tol)
    )
    a_valid = (
        a_path[0] == source
        and a_path[-1] == target
        and math.isclose(_sum_path_distance(G, a_path), a_dist, rel_tol=0.0, abs_tol=tol)
        and math.isclose(a_dist, nx_dist, rel_tol=0.0, abs_tol=tol)
    )

    return {
        "passed": d_valid and a_valid,
        "nx_distance_m": nx_dist,
        "nx_path_len": len(nx_path),
        "dijkstra": {"valid": d_valid, "distance_m": d_dist, **d_stats},
        "astar": {"valid": a_valid, "distance_m": a_dist, **a_stats},
    }


def benchmark_routing(
    G,
    pairs: list[tuple] | None = None,
    num_pairs: int = 10,
    seed: int = 42,
    output_path: str = "routing_benchmark.png",
) -> dict:
    #Benchmark Dijkstra vs. A* on node pairs and save a comparison bar chart.

    #If `pairs` is None, samples `num_pairs` reachable (source, target) pairs from G.
    #Saves a two-panel matplotlib chart (nodes visited and runtime in ms) to `output_path`.
    
    import matplotlib.pyplot as plt
    import networkx as nx

    if pairs is None:
        rng = random.Random(seed)
        nodes = list(G.nodes)
        if len(nodes) < 2:
            raise ValueError("Graph needs at least 2 nodes to benchmark.")

        pairs = []
        attempts = 0
        max_attempts = num_pairs * 20
        while len(pairs) < num_pairs and attempts < max_attempts:
            attempts += 1
            u, v = rng.sample(nodes, 2)
            if nx.has_path(G, u, v):
                pairs.append((u, v))

        if not pairs:
            raise ValueError("Could not find any reachable node pairs in the graph.")

    d_nodes, d_times = [], []
    a_nodes, a_times = [], []

    for u, v in pairs:
        _, _, d_stats = shortest_path(G, u, v, method="dijkstra")
        _, _, a_stats = shortest_path(G, u, v, method="astar")
        d_nodes.append(d_stats["nodes_visited"])
        d_times.append(d_stats["runtime_ms"])
        a_nodes.append(a_stats["nodes_visited"])
        a_times.append(a_stats["runtime_ms"])

    n = len(pairs)
    d_avg_nodes = sum(d_nodes) / n
    a_avg_nodes = sum(a_nodes) / n
    d_avg_ms = sum(d_times) / n
    a_avg_ms = sum(a_times) / n

    # Build a clean two-panel comparison chart for the presentation.
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 4.5))
    methods = ["Dijkstra", "A* (Haversine)"]
    colors = ["#5B8FF9", "#5AD8A6"]

    bars1 = ax1.bar(methods, [d_avg_nodes, a_avg_nodes], color=colors, width=0.5)
    ax1.set_title(f"Average Nodes Visited ({n} Routes)")
    ax1.set_ylabel("Nodes Visited")
    ax1.grid(axis="y", linestyle="--", alpha=0.4)
    ax1.bar_label(bars1, fmt="%.1f", padding=3)

    bars2 = ax2.bar(methods, [d_avg_ms, a_avg_ms], color=colors, width=0.5)
    ax2.set_title(f"Average Runtime ({n} Routes)")
    ax2.set_ylabel("Runtime (ms)")
    ax2.grid(axis="y", linestyle="--", alpha=0.4)
    ax2.bar_label(bars2, fmt="%.2f", padding=3)

    fig.suptitle("Custom Routing Benchmark: Dijkstra vs. A*", fontsize=13, fontweight="bold")
    fig.tight_layout()
    fig.savefig(output_path, dpi=200, bbox_inches="tight")
    plt.close(fig)

    return {
        "num_pairs": n,
        "dijkstra_avg_nodes": d_avg_nodes,
        "astar_avg_nodes": a_avg_nodes,
        "dijkstra_avg_ms": d_avg_ms,
        "astar_avg_ms": a_avg_ms,
        "chart_path": output_path,
    }