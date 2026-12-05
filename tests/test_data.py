
import pandas as pd
import networkx as nx
import pytest

from explorer.data import load_attractions, load_graph
from explorer.contracts import ATTRACTION_COLUMNS


def test_load_attractions():
    df = load_attractions()
    assert isinstance(df, pd.DataFrame)
    assert not df.empty


def test_attraction_columns():
    df = load_attractions()
    assert list(df.columns) == list(ATTRACTION_COLUMNS)


def test_no_missing_values():
    df = load_attractions()
    assert not df.isnull().any().any()


def test_no_duplicate_attractions():
    df = load_attractions()
    assert df["name"].is_unique


def test_attraction_ratings():
    df = load_attractions()
    assert df["rating"].between(0, 5).all()


def test_attraction_coordinates():
    df = load_attractions()
    assert df["lat"].between(-90, 90).all()
    assert df["lon"].between(-180, 180).all()


def test_visit_duration():
    df = load_attractions()
    assert (df["visit_min"] > 0).all()


@pytest.mark.parametrize("mode", ["walk", "bike", "drive"])
def test_load_graph(mode):
    graph = load_graph(mode)
    assert isinstance(graph, nx.MultiDiGraph)
    assert graph.number_of_nodes() > 0
    assert graph.number_of_edges() > 0


def test_default_graph():
    graph = load_graph()
    assert graph.number_of_nodes() > 0
    assert graph.number_of_edges() > 0


def test_invalid_travel_mode():
    with pytest.raises(ValueError, match="Unsupported travel mode"):
        load_graph("invalid")


def test_missing_graph_file(monkeypatch, tmp_path):
    monkeypatch.setattr("explorer.data.DATA_DIR", tmp_path)

    with pytest.raises(FileNotFoundError):
        load_graph("walk")
