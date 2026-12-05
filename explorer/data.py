from pathlib import Path

import pandas as pd
import osmnx as ox

from .contracts import ATTRACTION_COLUMNS

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def load_attractions() -> pd.DataFrame:
    df = pd.read_csv(DATA_DIR / "attractions.csv")
    return df[ATTRACTION_COLUMNS]


def load_graph(mode: str = "walk"):
    if mode not in ("walk", "bike", "drive"):
        raise ValueError(f"Unsupported travel mode: {mode}")

    graph_path = DATA_DIR / f"new_haven_{mode}.graphml"

    if not graph_path.exists():
        raise FileNotFoundError(
            f"Road network file not found: {graph_path}"
        )

    return ox.load_graphml(filepath=graph_path)