# Part 3: Attraction scoring and itinerary ordering (explorer/recommender.py).
#
# Implements:
# - score_attractions(df, interests, start_lat, start_lon): ranks New Haven
#   attractions by rating, interest match, and distance from the starting point.
# - plan_order(names, travel_min, visit_min, start, budget_min): builds an initial
#   route with Nearest-Neighbor and improves it with 2-opt local search while
#   staying inside the user's time budget.
from __future__ import annotations

import math

import pandas as pd

# Scoring weights (easy to tune or explain in a presentation):
# - Rating is on a 0-5 scale (most New Haven stops are 4.2-4.8).
# - Matching a user's selected interest adds +2.5 so relevant categories rise
#   above slightly higher-rated non-matching places.
# - Each km from the start subtracts 0.5 points so nearby downtown stops are
#   favored over distant outliers unless those outliers are strongly preferred.
INTEREST_BONUS = 2.5
DISTANCE_PENALTY_PER_KM = 0.5


# Return straight-line great-circle distance in metres between two points.
def _haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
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


# Return a copy of df with a 'score' column, sorted best-first.
# Scoring formula for each attraction:
#     score = rating + interest_bonus - 0.5 * distance_km
# Where:
#     - rating: Google/curated rating (0 to 5)
#     - interest_bonus: +2.5 if category is in `interests`, else 0.0
#     - distance_km: straight-line km from (start_lat, start_lon)
def score_attractions(
    df: pd.DataFrame,
    interests: list[str],
    start_lat: float,
    start_lon: float,
) -> pd.DataFrame:
    out = df.copy()
    if out.empty:
        out["score"] = pd.Series(dtype=float)
        return out

    # Compute straight-line distance (in km) from the user's starting point.
    dist_km = out.apply(
        lambda row: _haversine_m(
            start_lat, start_lon, float(row["lat"]), float(row["lon"])
        )
        / 1000.0,
        axis=1,
    )

    # Normalize category strings so matching is case-insensitive.
    interest_set = {item.strip().lower() for item in interests}
    if interest_set:
        matches = (
            out["category"].astype(str).str.strip().str.lower().isin(interest_set)
        )
        interest_bonus = matches.astype(float) * INTEREST_BONUS
    else:
        interest_bonus = 0.0

    out["score"] = (
        out["rating"].astype(float) + interest_bonus - DISTANCE_PENALTY_PER_KM * dist_km
    )

    return out.sort_values(
        by=["score", "rating"], ascending=[False, False]
    ).reset_index(drop=True)


# Compute total travel minutes along a sequence [start, stop_1, ..., stop_k].
def _route_travel_min(route: list[str], travel_min) -> float:
    total = 0.0
    for a, b in zip(route, route[1:]):
        total += travel_min(a, b)
    return total


# Improve an open route [start, s1, s2, ..., sk] using 2-opt edge swaps.
#
# How 2-opt works:
# - Index 0 (`start`) stays fixed because the trip must begin at `start`.
# - For every pair of indices (i, j) with 1 <= i < j < len(route), we test
#   reversing the middle segment route[i : j + 1].
# - Visually, if the path goes ... -> A -> B -> ... -> C -> D -> ..., reversing
#   [B ... C] removes the two edges (A->B) and (C->D) and replaces them with
#   (A->C) and (B->D), which uncrosses overlapping paths.
# - Because road networks can have one-way streets (directed graphs), we
#   recompute the candidate route's total travel time directly using cached
#   `travel_min` calls and accept the swap whenever it strictly reduces time.
# - Note: Visit durations are unchanged by reordering, so any reduction in
#   travel time is guaranteed to keep the itinerary within `budget_min`.
def _two_opt(route: list[str], travel_min) -> list[str]:
    best = list(route)
    best_travel = _route_travel_min(best, travel_min)

    improved = True
    while improved:
        improved = False
        for i in range(1, len(best) - 1):
            for j in range(i + 1, len(best)):
                # Reverse the slice from index i through j (inclusive).
                candidate = best[:i] + best[i : j + 1][::-1] + best[j + 1 :]
                candidate_travel = _route_travel_min(candidate, travel_min)

                if candidate_travel + 1e-9 < best_travel:
                    best = candidate
                    best_travel = candidate_travel
                    improved = True
                    break  # Restart from the improved route (first-improvement)
            if improved:
                break

    return best


# Select and order a subset of attractions that fits inside `budget_min`.
# Step 1 (Nearest-Neighbor): Greedily pick the closest unvisited attraction
# whose travel time + visit duration fits in the remaining time budget.
# Step 2 (2-opt): Reorder the chosen stops to eliminate inefficient detours
# or crossed paths without changing which stops are visited.
def plan_order(
    names: list[str],
    travel_min,
    visit_min: dict,
    start: str,
    budget_min: float,
) -> list[str]:
    if not names or budget_min <= 0:
        return []

    # Step 1: Nearest-Neighbor heuristic within time budget
    order: list[str] = []
    remaining = list(names)
    current = start
    used_min = 0.0

    while remaining:
        # Only consider stops that still fit in the remaining time budget.
        feasible = [
            stop
            for stop in remaining
            if used_min + travel_min(current, stop) + visit_min[stop] <= budget_min
        ]
        if not feasible:
            break

        next_stop = min(feasible, key=lambda stop: travel_min(current, stop))
        used_min += travel_min(current, next_stop) + visit_min[next_stop]
        order.append(next_stop)
        remaining.remove(next_stop)
        current = next_stop

    # Step 2: 2-opt local search to shorten travel time
    if len(order) >= 2:
        optimized_route = _two_opt([start, *order], travel_min)
        order = optimized_route[1:]  # Strip `start` so only stops are returned

    return order