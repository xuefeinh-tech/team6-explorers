"""Builds the folium map for an Itinerary."""
from __future__ import annotations

import folium

from .contracts import Itinerary

CATEGORY_COLORS = {
    "art": "purple", "history": "darkred", "nature": "green",
    "food": "orange", "science": "blue", "entertainment": "pink",
}


def build_map(itin: Itinerary, all_attractions=None) -> folium.Map:
    m = folium.Map(location=[itin.start_lat, itin.start_lon], zoom_start=14, tiles="cartodbpositron")

    # faint grey dots for attractions that were not picked
    if all_attractions is not None:
        picked = {s.name for s in itin.stops}
        for r in all_attractions.itertuples(index=False):
            if r.name not in picked:
                folium.CircleMarker([r.lat, r.lon], radius=4, color="#999", fill=True,
                                    fill_opacity=0.5, tooltip=f"{r.name} ({r.category})").add_to(m)

    folium.Marker([itin.start_lat, itin.start_lon], tooltip=f"Start: {itin.start_name}",
                  icon=folium.Icon(color="black", icon="home")).add_to(m)

    for i, s in enumerate(itin.stops, 1):
        folium.Marker(
            [s.lat, s.lon],
            tooltip=f"{i}. {s.name}",
            popup=folium.Popup(f"<b>{i}. {s.name}</b><br>{s.category} · ★{s.rating:.1f}<br>{s.visit_min} min", max_width=220),
            icon=folium.DivIcon(html=(
                f'<div style="background:{CATEGORY_COLORS.get(s.category, "gray")};color:#fff;'
                f'border-radius:50%;width:26px;height:26px;line-height:26px;text-align:center;'
                f'font-weight:700;border:2px solid #fff;box-shadow:0 0 3px #0006">{i}</div>')),
        ).add_to(m)

    for leg in itin.legs:
        folium.PolyLine(leg.coords, weight=5, opacity=0.8, color="#1f6feb",
                        tooltip=f"{leg.from_name} → {leg.to_name}: {leg.distance_m/1000:.2f} km, {leg.travel_min:.0f} min").add_to(m)

    pts = [(itin.start_lat, itin.start_lon)] + [(s.lat, s.lon) for s in itin.stops]
    if len(pts) > 1:
        m.fit_bounds(pts, padding=(30, 30))
    return m
