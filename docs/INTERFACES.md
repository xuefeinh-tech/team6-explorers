# Module interfaces (read this before you start coding)

The app (`app.py`) is already wired up and runs. Each of you creates **one file** in
`explorer/`. As soon as your file exists with the functions below, the app uses it
instead of the placeholder in `explorer/fallbacks.py`. The placeholders show a working
example of every function, so copy their signatures exactly.

Run the app: `pip install -r requirements.txt` then `streamlit run app.py`
Run the tests: `pytest`

---

## Part 1 — Data → `explorer/data.py`

```python
def load_attractions() -> pd.DataFrame: ...
def load_graph(mode: str = "walk"): ...   # mode: "walk" | "bike" | "drive"
```

- `load_attractions()` columns, exactly: `name, category, rating, lat, lon, visit_min`
  - `category` is one of: `art, history, nature, food, science, entertainment`
  - `visit_min` = suggested minutes at the place (int)
  - Save the CSV in `data/attractions.csv`. `data/attractions_sample.csv` is a starting point (coordinates are approximate, please verify them).
- `load_graph(mode)` returns an OSMnx graph loaded **from a local file** (e.g. `data/new_haven_walk.graphml` via `ox.load_graphml`) so the demo works offline. Node attributes `y` (lat), `x` (lon); edge attribute `length` (metres). Download once with `ox.graph_from_place("New Haven, Connecticut, USA", network_type=mode)` and save it.

## Part 2 — Routing → `explorer/routing.py`

```python
def nearest_node(G, lat: float, lon: float): ...
def shortest_path(G, source, target, method: str = "astar") -> tuple[list, float, dict]: ...
```

- `method` is `"astar"` or `"dijkstra"`.
- Returns `(path_nodes, distance_m, stats)` where `stats = {"nodes_visited": int, "runtime_ms": float}`. The app shows these stats, so the A* vs Dijkstra difference is visible in the demo.
- Raise `ValueError` if there is no path.

## Part 3 — Recommender → `explorer/recommender.py`

```python
def score_attractions(df, interests: list[str], start_lat: float, start_lon: float) -> pd.DataFrame: ...
def plan_order(names: list[str], travel_min, visit_min: dict, start: str, budget_min: float) -> list[str]: ...
```

- `score_attractions` returns `df` with an added `score` column, **sorted best first**.
- `plan_order` gets the candidate names and must return the visiting order (a subset that fits).
  - `travel_min(a, b)` is a function that gives travel minutes between any two names (including `start`); it already calls Part 2's routing and caches results.
  - `visit_min[name]` = minutes spent at that stop.
  - Total of travel + visits must be ≤ `budget_min`.
  - Placeholder uses greedy nearest-neighbour; the real one adds 2-opt.

## Part 4 — UI + integration (Fei)

`app.py`, `explorer/integration.py`, `explorer/map_view.py`, `explorer/contracts.py`.
Please don't change `contracts.py` without telling the team.
