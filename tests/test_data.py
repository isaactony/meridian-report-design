"""The tables fit together, and the independent figures the model is compared with add up."""
import json
from pathlib import Path

import pandas as pd
import pytest

from model.build import LINKS, TABLES

DATA = Path(__file__).parents[1] / "data"
EXPECTED = json.loads((DATA / "expected.json").read_text())


@pytest.fixture(scope="module")
def tables():
    return {name: pd.read_parquet(DATA / f"{source}.parquet") for name, (source, _) in TABLES.items()}


def test_the_files_have_the_columns_the_model_reads(tables):
    for name, (_, columns) in TABLES.items():
        assert set(columns) <= set(tables[name].columns), name


@pytest.mark.parametrize("link", LINKS, ids=lambda x: f"{x[0]}-{x[2]}")
def test_every_row_finds_its_match(tables, link):
    a, b, c, d = link
    assert tables[c][d].is_unique
    assert set(tables[a][b]) <= set(tables[c][d])


@pytest.mark.parametrize("store", EXPECTED["stores"])
def test_the_effects_add_up_to_the_gap(store):
    e = EXPECTED["stores"][store]
    assert e["Effect of orders"] + e["Effect of basket size"] + e["Effect of discount"] == pytest.approx(e["Net sales"] - e["Target"], abs=2)


def test_net_sales_and_orders_match_the_table(tables):
    s = tables["Sales"].merge(tables["Store"], on="store_id")
    s = s[pd.to_datetime(s.date) >= "2025-07-01"].groupby("store").agg(net=("net_sales", "sum"), orders=("order_id", "nunique"))
    for store, e in EXPECTED["stores"].items():
        assert s.loc[store, "net"] == pytest.approx(e["Net sales"], abs=1)
        assert s.loc[store, "orders"] == e["Orders"]
