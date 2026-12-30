"""Every name a measure uses exists. A typo would otherwise show up only once the model is published."""
import json
import re

import pytest

from model.build import FIELDS, LINKS, TABLES, model
from model.measures import M

NO_TEXT = {n: re.sub(r'"[^"]*"', '""', m["dax"]) for n, m in M.items()}
MADE_HERE = {"Break down by", "Compare"}


@pytest.mark.parametrize("name", M)
def test_names_exist(name):
    dax = NO_TEXT[name]
    for quoted, plain, column in re.findall(r"(?:'([^']+)'|\b([A-Za-z]\w*))?\[([^\]]+)\]", dax):
        t = quoted or plain
        if t:
            assert t in MADE_HERE or column in TABLES[t][1], f"{t}[{column}]"
        elif not column.startswith("@"):
            assert column in M, column


@pytest.mark.parametrize("name", M)
def test_calendar_is_quoted(name):
    """CALENDAR is also a DAX function, so the table needs quotes."""
    assert not re.search(r"(?<!')\bCalendar\b", NO_TEXT[name])


@pytest.mark.parametrize("name", M)
def test_brackets_and_variables(name):
    dax = NO_TEXT[name]
    assert dax.count("(") == dax.count(")")
    clash = {"months", "top", "moves", "points", "before", "date", "month", "year"}          # the first five failed once the model was published
    assert not clash & {v.lower() for v in re.findall(r"\bVAR\s+(\w+)", dax)}


def test_no_measure_shares_a_name_with_a_column():
    assert not {n.lower() for n in M} & {c.lower() for c in TABLES["Sales"][1]}


def test_links_and_field_parameter_use_real_columns():
    for a, b, c, d in LINKS:
        assert b in TABLES[a][1] and d in TABLES[c][1]
    for _, t, c in FIELDS:
        assert c in TABLES[t][1]


def test_the_definition_is_plain_json():
    tables = json.loads(json.dumps(model("https://example")))["model"]["tables"]
    assert len({t["name"] for t in tables}) == len(tables) == len(TABLES) + 2
