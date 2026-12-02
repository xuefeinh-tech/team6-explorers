# team6-explorers

DSCI-6602 final project — Team 6 Explorers. A New Haven day-trip planner: pick your
interests and how much time you have, and it recommends attractions, finds the best
visiting order, and draws the route on a map.

## Run it

```bash
pip install -r requirements.txt
streamlit run app.py
pytest
```

## Project layout

```
app.py                     Streamlit UI (Part 4)
explorer/
  contracts.py             shared data types (Itinerary, Stop, Leg)
  integration.py           pipeline: recommend -> route -> order -> timeline (Part 4)
  map_view.py              folium map (Part 4)
  fallbacks.py             placeholders until Parts 1-3 land
  data.py                  Part 1 (to add)
  routing.py               Part 2 (to add)
  recommender.py           Part 3 (to add)
data/                      attractions CSV + saved road network
tests/
docs/INTERFACES.md         function signatures each part must provide
```

Start with **docs/INTERFACES.md**.
