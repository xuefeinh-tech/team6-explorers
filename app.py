"""New Haven day-trip planner — Streamlit front end (Part 4).

Run:  streamlit run app.py
"""
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from explorer.contracts import CATEGORIES
from explorer.integration import fmt_clock, load_modules, plan_trip
from explorer.map_view import build_map

st.set_page_config(page_title="Team 6 Explorers", page_icon="🧭", layout="wide")


@st.cache_data
def attractions() -> pd.DataFrame:
    api, _ = load_modules()
    return api.load_attractions()


df = attractions()

# Starting points: a few common ones plus every attraction.
START_POINTS = {
    "Union Station": (41.2973, -72.9265),
    "New Haven Green": (41.3083, -72.9255),
    "University of New Haven": (41.2919, -72.9608),
}
for r in df.itertuples(index=False):
    START_POINTS.setdefault(r.name, (r.lat, r.lon))

# ---------------- sidebar: user input ----------------
with st.sidebar:
    st.title("🧭 Explorers")
    st.caption("Plan a day in New Haven")

    start_name = st.selectbox("Start from", list(START_POINTS))
    start_time = st.time_input("Start time", value=pd.Timestamp("10:00").time(), step=900)
    hours = st.slider("Time budget (hours)", 1.0, 10.0, 4.0, 0.5)
    interests = st.multiselect("Interests", CATEGORIES, default=["art", "food"])
    mode = st.radio("Travel by", ["walk", "bike", "drive"], horizontal=True)
    return_to_start = st.checkbox("Return to start", value=False)

    with st.expander("Algorithm settings"):
        method = st.radio("Shortest path", ["astar", "dijkstra"],
                          format_func=lambda x: {"astar": "A*", "dijkstra": "Dijkstra"}[x], horizontal=True)
        max_candidates = st.slider("Candidate attractions", 3, 15, 8)

    go = st.button("Plan my trip", type="primary", width="stretch")

# ---------------- run the pipeline ----------------
if go or "itin" not in st.session_state:
    lat, lon = START_POINTS[start_name]
    with st.spinner("Finding the best route..."):
        st.session_state.itin = plan_trip(
            interests=interests, budget_min=hours * 60, start=(start_name, lat, lon),
            mode=mode, method=method, max_candidates=max_candidates, return_to_start=return_to_start,
        )
        st.session_state.start_hhmm = start_time.strftime("%H:%M")

itin = st.session_state.itin
hhmm = st.session_state.start_hhmm

st.header("Your New Haven day trip")
for note in itin.notes:
    st.info(note)

c1, c2, c3, c4 = st.columns(4)
c1.metric("Stops", len(itin.stops))
c2.metric("Total time", f"{itin.total_min / 60:.1f} h")
c3.metric("Distance", f"{itin.total_distance_m / 1000:.2f} km")
c4.metric("Finish at", fmt_clock(hhmm, itin.total_min))

# Map across the full width, then schedule and routing stats below it.
components.html(build_map(itin, df)._repr_html_(), height=520)

left, right = st.columns([3, 1])
with left:
    st.subheader("Schedule")
    if itin.stops:
        rows = []
        for i, s in enumerate(itin.stops, 1):
            leg = itin.legs[i - 1]
            rows.append({
                "#": i, "Place": s.name, "Type": s.category, "★": s.rating,
                "Arrive": fmt_clock(hhmm, s.arrive_min), "Leave": fmt_clock(hhmm, s.depart_min),
                "Travel": f"{leg.travel_min:.0f} min",
            })
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    else:
        st.write("Nothing fits yet — adjust the settings on the left.")

with right:
    st.subheader("Routing stats")
    rs = itin.routing_stats
    st.write(
        f"Algorithm: **{'A*' if rs.get('method') == 'astar' else 'Dijkstra'}**  \n"
        f"Road graph: **{'yes' if rs.get('road_graph') else 'no'}**  \n"
        f"Path queries: {rs.get('queries', 0)}  \n"
        f"Nodes visited: {rs.get('nodes_visited', 0):,}  \n"
        f"Time: {rs.get('runtime_ms', 0):.1f} ms"
    )

with st.expander("All attractions"):
    st.dataframe(df, hide_index=True, width="stretch")
