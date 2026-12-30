"""The report reads only fields that exist, its visuals fit the page and the phone, and it can be read without a mouse or full colour vision."""
import json
import re

import pytest

from model.build import TABLES
from model.measures import M
from report import specs
from report.build import BOOKMARKS, INK, MUTED, files

FILES = {k: v for k, v in files("model").items() if isinstance(v, dict)}
VISUALS = {v["name"]: v for k, v in FILES.items() if k.endswith("/visual.json")}
PAGES = {v["name"]: v for k, v in FILES.items() if k.endswith("/page.json")}
PHONE = {k.split("/")[-2]: v for k, v in FILES.items() if k.endswith("/mobile.json")}
OTHER = {("Break down by", "Break down by"), ("Break down by", "Fields"), ("Compare", "Time")}


def page_of(name):
    return name.split("_")[0]


def look(v, group):
    return v["visual"]["visualContainerObjects"][group][0]["properties"]


def fields(x):
    if isinstance(x, dict):
        for kind in ("Column", "Measure"):
            if kind in x and "Property" in x[kind]:
                source = x[kind]["Expression"]["SourceRef"]
                if "Entity" in source:
                    yield kind, source["Entity"], x[kind]["Property"]
        for v in x.values():
            yield from fields(v)
    elif isinstance(x, list):
        for v in x:
            yield from fields(v)


@pytest.mark.parametrize("name", [*VISUALS, *PAGES])
def test_fields_exist(name):
    for kind, table, field in fields(VISUALS.get(name) or PAGES[name]):
        assert field in M if kind == "Measure" else (table, field) in OTHER or field in TABLES[table][1], (table, field)


@pytest.mark.parametrize("name", VISUALS)
def test_alt_text(name):
    text = look(VISUALS[name], "general")["altText"]["expr"]
    assert "Measure" in text or len(text["Literal"]["Value"].strip("'")) > 3


@pytest.mark.parametrize("page", PAGES)
def test_visuals_fit_and_do_not_overlap(page):
    boxes = [(n, v["position"]) for n, v in VISUALS.items() if page_of(n) == page and not v.get("isHidden")]
    for i, (n, a) in enumerate(boxes):
        assert a["x"] >= 0 and a["x"] + a["width"] <= PAGES[page]["width"] and a["y"] + a["height"] <= PAGES[page]["height"], n
        for m, b in boxes[i + 1:]:
            apart = a["x"] + a["width"] <= b["x"] or b["x"] + b["width"] <= a["x"] or a["y"] + a["height"] <= b["y"] or b["y"] + b["height"] <= a["y"]
            assert apart, (n, m)


@pytest.mark.parametrize("page", PAGES)
def test_every_visual_has_its_own_place_in_the_tab_order(page):
    order = [v["position"]["tabOrder"] for n, v in VISUALS.items() if page_of(n) == page]
    assert len(set(order)) == len(order)


def test_phone_layouts_fit_and_do_not_overlap():
    assert {page_of(n) for n in PHONE} == {"performance", "diagnosis"}
    for page in ("performance", "diagnosis"):
        boxes = [v["position"] for n, v in PHONE.items() if page_of(n) == page]
        for i, a in enumerate(boxes):
            assert a["x"] + a["width"] <= 324
            for b in boxes[i + 1:]:
                assert a["x"] + a["width"] <= b["x"] or b["x"] + b["width"] <= a["x"] or a["y"] + a["height"] <= b["y"] or b["y"] + b["height"] <= a["y"]


def brightness(hexcode):
    parts = [int(hexcode[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = (p / 12.92 if p <= .03928 else ((p + .055) / 1.055) ** 2.4 for p in parts)
    return .2126 * r + .7152 * g + .0722 * b


@pytest.mark.parametrize("text", [INK, MUTED, specs.HOT])
def test_text_has_enough_contrast(text):
    for back in ("#ffffff", "#e9edf0"):
        if not (text == specs.HOT and back != "#ffffff"):
            assert (brightness(back) + .05) / (brightness(text) + .05) >= 4.5


def test_bookmarks_point_at_real_visuals():
    for name in BOOKMARKS:
        b = FILES[f"definition/bookmarks/{name}.bookmark.json"]
        assert set(b["options"]["targetVisualNames"]) <= set(VISUALS)


def test_tooltip_page_exists():
    used = re.findall(r'"section": \{"expr": \{"Literal": \{"Value": "\'(\w+)\'"', json.dumps(VISUALS))
    assert used and set(used) <= set(PAGES)
    assert all(PAGES[p]["type"] == "Tooltip" for p in used)


def test_drillthrough_brings_only_the_store():
    """With the period as well, the control chart would show 6 months instead of 36."""
    assert PAGES["diagnosis"]["pageBinding"]["acceptsFilterContext"] == "None"
