"""Writes the report as Power BI's own file format (PBIR): five pages, a tooltip page, slicers, drillthrough and phone layouts."""
import json
from pathlib import Path

from model.build import parts
from model.measures import M
from report import specs

BASE = "https://developer.microsoft.com/json-schemas/fabric/item/report"
DENEB = "deneb7E15AEF80B9E4D4F8E12924291ECE89A"
INK, MUTED = "#1b2733", "#5d6b78"
HERE = Path(__file__).parent


def lit(v):
    if isinstance(v, bool):
        v = str(v).lower()
    elif isinstance(v, (int, float)):
        v = f"{v}D"
    else:
        v = "'" + v.replace("'", "''") + "'"
    return {"expr": {"Literal": {"Value": v}}}


def colour(v):
    return {"solid": {"color": lit(v) if isinstance(v, str) else v}}


NOTHING = {"fill": [{"properties": {"show": lit(False)}}], "outline": [{"properties": {"show": lit(False)}}]}         # a shape that only carries its title


def field(ref):
    """'Store.region' is a column, 'Net sales' is a measure."""
    if ref in M:
        return {"Measure": {"Expression": {"SourceRef": {"Entity": "Sales"}}, "Property": ref}}
    t, c = ref.split(".")
    return {"Column": {"Expression": {"SourceRef": {"Entity": t}}, "Property": c}}


def bound(measure):
    return {"expr": field(measure)}


def projection(ref, name=None):
    p = {"field": field(ref), "queryRef": f"Sales.{ref}" if ref in M else ref, "nativeQueryRef": ref if ref in M else ref.split(".")[1]}
    if name:
        p["displayName"] = name
    return p


def one_of(ref, values, number=False):
    """A filter: this column is one of these values."""
    t, c = ref.split(".")
    return {"Version": 2, "From": [{"Name": "t", "Entity": t, "Type": 0}], "Where": [{"Condition": {"In": {
        "Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "t"}}, "Property": c}}],
        "Values": [[{"Literal": {"Value": f"{v}L" if number else f"'{v}'"}}] for v in values]}}}]}


def keep(name, ref, values, number=False):
    return {"name": name, "field": field(ref), "type": "Categorical", "filter": one_of(ref, values, number), "howCreated": "User"}


def frame(title=None, sub=None, alt="", size=11, pad=0, bold=True):
    """Title, subtitle and alt text of a visual. A title can be fixed text or the name of a measure."""
    text = bound(title) if title in M else lit(title or "")
    out = {"title": [{"properties": {"show": lit(bool(title)), "text": text, "fontSize": lit(size), "bold": lit(bold), "fontColor": colour(INK), "titleWrap": lit(True)}}],
           "background": [{"properties": {"show": lit(False)}}], "border": [{"properties": {"show": lit(False)}}], "visualHeader": [{"properties": {"show": lit(False)}}],
           "padding": [{"properties": {k: lit(pad) for k in ("top", "bottom", "left", "right")}}], "general": [{"properties": {"altText": bound(alt) if alt in M else lit(alt)}}]}
    if sub:
        out["subTitle"] = [{"properties": {"show": lit(True), "text": bound(sub) if sub in M else lit(sub), "fontSize": lit(9), "fontColor": colour(MUTED), "titleWrap": lit(True)}}]
    return out


class Page:
    def __init__(self, name, title, width=1280, height=720, **more):
        self.name, self.visuals, self.mobile = name, {}, {}
        self.page = {"$schema": f"{BASE}/definition/page/2.1.0/schema.json", "name": name, "displayName": title, "displayOption": "FitToPage", "height": height, "width": width,
                     "objects": {"background": [{"properties": {"color": colour("#ffffff"), "transparency": lit(0)}}], "outspace": [{"properties": {"color": colour("#f4f6f7"), "transparency": lit(0)}}]}, **more}

    def add(self, name, kind, box, query=None, objects=None, container=None, filters=None, phone=None, sync=None, sort=None):
        x, y, w, h = box
        n = len(self.visuals)
        v = {"visualType": kind, "drillFilterOtherVisuals": True, "objects": objects or {}, "visualContainerObjects": container or frame()}
        if query:
            v["query"] = {"queryState": {role: {"projections": ps} for role, ps in query.items()}}
            if sort:
                v["query"]["sortDefinition"] = {"sort": [{"field": field(sort[0]), "direction": sort[1]}]}
        if sync:
            v["syncGroup"] = {"groupName": sync, "fieldChanges": True, "filterChanges": True}
        full = f"{self.name}_{name}"
        out = {"$schema": f"{BASE}/definition/visualContainer/2.15.0/schema.json", "name": full,
               "position": {"x": x, "y": y, "z": n, "width": w, "height": h, "tabOrder": n}, "visual": v}
        if filters:
            out["filterConfig"] = {"filters": filters}
        self.visuals[full] = out
        if phone:
            px, py, pw, ph = phone
            self.mobile[full] = {"$schema": f"{BASE}/definition/visualContainerMobileState/2.8.0/schema.json", "position": {"x": px, "y": py, "z": n, "width": pw, "height": ph, "tabOrder": n}}
        return full

    def deneb(self, name, box, fields, spec, title, sub, alt, **k):
        objects = {"vega": [{"properties": {"provider": lit("vegaLite"), "jsonSpec": lit(json.dumps(spec, ensure_ascii=False)), "jsonConfig": lit(json.dumps(specs.CONFIG)), "version": lit("6.4.1"),
                                            "enableTooltips": lit(True), "enableContextMenu": lit(True), "enableSelection": lit(False), "enableHighlight": lit(False)}}]}
        return self.add(name, DENEB, box, {"dataset": [projection(f) for f in fields]}, objects, frame(title, sub, alt), **k)

    def slicer(self, name, box, ref, values=None, label="", mode="Dropdown", sync=None, single=True, filters=None, phone=None, number=False):
        general = [{"properties": {"filter": {"filter": one_of(ref, values, number)}}}] if values else []
        objects = {"data": [{"properties": {"mode": lit(mode)}}], "selection": [{"properties": {"singleSelect": lit(single), "strictSingleSelect": lit(single and bool(values))}}],
                   "header": [{"properties": {"show": lit(False)}}], "items": [{"properties": {"textSize": lit(10), "fontColor": colour(INK)}}]}
        if general:
            objects["general"] = general
        return self.add(name, "slicer", box, {"Values": [{**projection(ref), "active": True}]}, objects, frame(alt=label), sync=sync, filters=filters, phone=phone)

    def slider(self, name, box, ref, start, title):
        t, c = ref.split(".")
        where = {"Version": 2, "From": [{"Name": "t", "Entity": t, "Type": 0}], "Where": [{"Condition": {"Comparison": {
            "ComparisonKind": 0, "Left": {"Column": {"Expression": {"SourceRef": {"Source": "t"}}, "Property": c}}, "Right": {"Literal": {"Value": f"{start}D" if isinstance(start, float) else f"{start}L"}}}}}]}
        objects = {"data": [{"properties": {"mode": lit("Single"), "numericStart": lit(start)}}], "general": [{"properties": {"filter": {"filter": where}}}],
                   "header": [{"properties": {"show": lit(False)}}], "slider": [{"properties": {"show": lit(True), "color": colour(INK)}}], "numericInputStyle": [{"properties": {"fontColor": colour(INK), "textSize": lit(10)}}]}
        return self.add(name, "slicer", box, {"Values": [{**projection(ref), "active": True}]}, objects, frame(title, alt=title, size=10))

    def top(self, headline, sub, store=None, phone=False):
        """What every page starts with: page tabs, period, store and a headline written by a measure."""
        on = {"id": "selected"}
        self.add("tabs", "pageNavigator", (22, 8, 640, 34), objects={
            "layout": [{"properties": {"cellPadding": lit(4)}}],
            "text": [{"properties": {"fontColor": colour(MUTED), "fontSize": lit(10)}, "selector": {"id": "default"}}, {"properties": {"fontColor": colour(INK), "bold": lit(True), "fontSize": lit(10)}, "selector": on}],
            "fill": [{"properties": {"show": lit(False)}}], "outline": [{"properties": {"show": lit(False)}}],
            "accentBar": [{"properties": {"show": lit(False)}}, {"properties": {"show": lit(True), "color": colour(INK), "position": lit("Bottom"), "width": lit(3)}, "selector": on}]},
            container=frame(alt="Page tabs"))
        self.add("headline", "shape", (28, 46, 1224, 70), objects=NOTHING, container=frame(headline, sub, headline, size=16),
                 phone=(0, 0, 324, 130) if phone else None)
        self.period = self.slicer("period", (1112, 6, 140, 38), "Calendar.period", ["H2 2025"], "Half year", sync="period", phone=(0, 132, 160, 44) if phone else None,
                                  filters=[keep("later", "Calendar.period", ["H1 2024", "H2 2024", "H1 2025", "H2 2025"])])
        if store is not None:
            self.store = self.slicer("store", (950, 6, 154, 38), "Store.store", store.get("value"), "Store", sync=store.get("sync"))

    def ignore(self, source, target):
        self.page.setdefault("visualInteractions", []).append({"source": source, "target": target, "type": "NoFilter"})

    def files(self):
        out = {f"definition/pages/{self.name}/page.json": self.page}
        for n, v in self.visuals.items():
            out[f"definition/pages/{self.name}/visuals/{n}/visual.json"] = v
            if n in self.mobile:
                out[f"definition/pages/{self.name}/visuals/{n}/mobile.json"] = self.mobile[n]
        return out


def basis(p, box, hidden=False):
    name = p.slicer("basis", box, "Basis.compare_with", ["Target"], "Compare with target or last year", sync="basis")
    if hidden:
        p.visuals[name]["isHidden"] = True
    return name


BOOKMARKS = {"againsttarget": ("Against target", "Target"), "againstlastyear": ("Against last year", "Last year")}


def bookmarks():
    """Two bookmarks that set the hidden comparison slicer of the first page."""
    out = {"definition/bookmarks/bookmarks.json": {"$schema": f"{BASE}/definition/bookmarksMetadata/1.0.0/schema.json", "items": [{"name": "comparison", "displayName": "Comparison", "children": list(BOOKMARKS)}]}}
    for name, (label, value) in BOOKMARKS.items():
        out[f"definition/bookmarks/{name}.bookmark.json"] = {
            "$schema": f"{BASE}/definition/bookmark/2.1.0/schema.json", "name": name, "displayName": label,
            "options": {"applyOnlyToTargetVisuals": True, "targetVisualNames": ["performance_basis"], "suppressDisplay": True},
            "explorationState": {"version": "1.3", "activeSection": "performance", "sections": {"performance": {"visualContainers": {"performance_basis": {"singleVisual": {
                "visualType": "slicer", "objects": {"merge": {"general": [{"properties": {"filter": {"filter": one_of("Basis.compare_with", [value])}}}]}}}}}}}}}
    return out


def performance():
    p = Page("performance", "Performance")
    p.top("Headline 1", "Hover over a store for the breakdown. Right-click it and choose Drill through for its diagnosis.", phone=True)
    basis(p, (950, 6, 154, 38), hidden=True)
    p.add("comparison", "bookmarkNavigator", (800, 6, 300, 38), objects={
        "bookmarks": [{"properties": {"bookmarkGroup": lit("comparison"), "selectedBookmark": lit("againsttarget"), "allowDeselectionBookmark": lit(False)}}],
        "text": [{"properties": {"fontColor": colour(MUTED), "fontSize": lit(10)}, "selector": {"id": "default"}}, {"properties": {"fontColor": colour(INK), "bold": lit(True), "fontSize": lit(10)}, "selector": {"id": "selected"}}],
        "fill": [{"properties": {"show": lit(True), "fillColor": colour("#ffffff")}, "selector": {"id": "default"}}, {"properties": {"show": lit(True), "fillColor": colour("#e9edf0")}, "selector": {"id": "selected"}}],
        "outline": [{"properties": {"show": lit(True), "lineColor": colour("#dfe4e8")}, "selector": {"id": "default"}}]}, container=frame(alt="Compare with target or with last year"), phone=(0, 180, 324, 44))
    cols = [("Store.store", "Store", 110), ("Of baseline", "Achieved", 72), ("Gap bar", "Gap", 172), ("Largest cause", "Largest cause", 130), ("Trend", "Share of target, 24 months", 172), ("Bullet", "Progress to it", 172),
            ("Net sales", "Net sales", 90), ("Refund rate", "Refunded", 76), ("Rank move", "Rank move", 84), ("Store.region", "Region", 80)]
    ref = {c: (f"Sales.{c}" if c in M else c) for c, _, _ in cols}

    def painted(c, measure):
        return {"properties": {"fontColor": colour(bound(measure))}, "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}], "metadata": ref[c]}}
    objects = {"grid": [{"properties": {"imageHeight": lit(24), "imageWidth": lit(150), "rowPadding": lit(3), "gridVertical": lit(False), "gridHorizontal": lit(True), "gridHorizontalColor": colour("#e9edf0"), "outlineColor": colour("#dfe4e8"), "textSize": lit(10)}}],
               "columnHeaders": [{"properties": {"fontColor": colour(MUTED), "backColor": colour("#ffffff"), "fontSize": lit(9), "autoSizeColumnWidth": lit(False)}}],
               "values": [{"properties": {"backColorPrimary": colour("#ffffff"), "backColorSecondary": colour("#ffffff"), "fontColorPrimary": colour(INK), "fontColorSecondary": colour(INK)}},
                          painted("Of baseline", "Colour of share"), painted("Refund rate", "Colour of refunds")],
               "total": [{"properties": {"totals": lit(False)}}],
               "columnWidth": [{"properties": {"value": lit(w)}, "selector": {"metadata": ref[c]}} for c, _, w in cols]}
    look = frame(alt="One row per store: share achieved, gap, largest cause, 24-month trend, net sales, refunds and rank. Lowest share first.")
    look["visualTooltip"] = [{"properties": {"show": lit(True), "type": lit("Canvas"), "section": lit("storetip")}}]
    p.add("stores", "tableEx", (28, 118, 1224, 590), {"Values": [projection(c, n) for c, n, _ in cols]}, objects, look, sort=("Of baseline", "Ascending"), phone=(0, 230, 324, 520))
    return p


GAP = ["Step.step_sort", "Step name", "Step value"]


def variance():
    p = Page("variance", "Variance")
    p.top("Headline 2", "Planned basket and discount come from the same months a year earlier. Planned orders are what the target would then need.", {"value": ["Brighton"], "sync": "store"})
    basis(p, (788, 6, 154, 38))
    p.deneb("gap", (28, 118, 650, 500), GAP, specs.waterfall(), "How the gap opened", "The bars start above zero so that the steps are readable", "Headline 2", filters=[keep("gapsteps", "Step.chart", ["gap"])])
    p.add("refunds", "shape", (28, 632, 650, 60), objects=NOTHING, container=frame("Refund note", alt="Refund note", size=10, bold=False))
    p.deneb("drivers", (706, 118, 546, 520), ["Compare store.compare_store", "Step.step_sort", "Step value of each store", "Gap of each store", "Is this store"], specs.drivers(), "The same split for every shop",
            "All bars share one scale, largest shortfall first", "Bars for orders, basket size and discount for each of the 15 shops, with the picked store in dark", filters=[keep("driversteps", "Step.chart", ["gap"]), keep("three", "Step.step_sort", [2, 3, 4], True)])
    return p


def diagnosis():
    f = {"name": "drillstore", "field": field("Store.store"), "type": "Categorical", "howCreated": "Drillthrough", "filter": one_of("Store.store", ["Bristol"])}
    p = Page("diagnosis", "Diagnosis", type="Drillthrough", filterConfig={"filters": [f]},
             pageBinding={"name": "drillbinding", "type": "Drillthrough", "acceptsFilterContext": "None", "parameters": [{"name": "Param_drillstore", "boundFilter": "drillstore", "fieldExpr": field("Store.store")}]})
    p.top("Headline 3", "Limits come from the first 18 months, January 2023 to June 2024.", phone=True)
    c = p.deneb("control", (28, 118, 660, 270), ["Calendar.month_start", "Of target", "Normal share", "Lower limit", "Upper limit"], specs.control(), "Monthly sales as a share of target",
                "Points outside the shaded band are unlikely to be chance", "Headline 3", phone=(0, 180, 324, 210))
    p.ignore(p.period, c)
    p.deneb("week", (28, 396, 660, 300), ["Calendar.week_start", "Calendar.weekday_sort", "Orders", "Orders 52 weeks earlier"], specs.heatmap(), "Orders by weekday and week",
            "Darker means more orders. The right column compares each weekday with 52 weeks earlier", "Heatmap of orders for each weekday and week, with the change on last year for each weekday")
    p.deneb("peers", (714, 118, 538, 350), ["Metric.metric", "Metric.metric_sort", "Metric.good_direction", "Compare store.compare_store", "Similar store value", "Similar store label", "Is this store"], specs.peers(),
            "Compared with similar stores", "Similar stores named", "Six measures of this store beside its four most similar stores", phone=(0, 396, 324, 270))
    p.add("reasons", "clusteredBarChart", (714, 480, 538, 216), {"Category": [{**projection("Returns.reason"), "active": True}], "Y": [projection("Refunds")]},
          {"valueAxis": [{"properties": {"show": lit(False), "gridlineShow": lit(False)}}], "labels": [{"properties": {"show": lit(True), "fontSize": lit(9), "color": colour(INK), "labelDisplayUnits": lit(1000), "labelPrecision": lit(1)}}],
           "categoryAxis": [{"properties": {"showAxisTitle": lit(False), "preferredCategoryWidth": lit(20), "innerPadding": lit(30), "fontSize": lit(9), "labelColor": colour(INK)}}], "dataPoint": [{"properties": {"fill": colour("#8fa1b0")}}]},
          frame("Why goods came back", "Refunds by stated reason", "Refunds by reason, largest first"), sort=("Refunds", "Descending"), phone=(0, 672, 324, 200))
    return p


def products():
    p = Page("products", "Products")
    p.top("Headline 4", "Compared with the same months a year earlier. List prices did not change, so there is no price effect.", {})
    p.deneb("mix", (28, 118, 600, 280), GAP, specs.waterfall(cut=False), "What changed net sales", "Mix is the effect of selling dearer or cheaper products", "Headline 4", filters=[keep("mixsteps", "Step.chart", ["mix"])])
    p.deneb("pareto", (28, 410, 600, 286), ["Product.product_name", "Net sales"], specs.pareto(), "How concentrated sales are", "Follows the period and the store", "Running share of net sales by product, best selling first")
    pair = p.deneb("pairs", (654, 118, 598, 350), ["Pair A.subcategory_a", "Pair B.subcategory_b", "Pair lift"], specs.pairs(), "What sells together",
                   "All stores and years. Orange pairs share an order far more often than chance", "Matrix of product groups bought together, compared with chance")
    p.ignore(p.period, pair)
    p.ignore(p.store, pair)
    name = p.slicer("breakdown", (1112, 474, 140, 38), "Break down by.Break down by", None, "Break down by")
    p.visuals[name]["visual"]["objects"]["general"] = [{"properties": {"filter": {"filter": one_of("Break down by.Fields", ["''Product''[category]"])}}}]
    p.add("breakdowntable", "pivotTable", (654, 480, 440, 216), {"Rows": [{**projection("Product.category"), "active": True}], "Columns": [{**projection("Compare.Time"), "active": True}], "Values": [projection("Net sales")]},
          {"rowHeaders": [{"properties": {"showExpandCollapseButtons": lit(False), "stepped": lit(False)}}], "subTotals": [{"properties": {"rowSubtotals": lit(False), "columnSubtotals": lit(False)}}], "grid": [{"properties": {"textSize": lit(9), "gridHorizontal": lit(True), "gridHorizontalColor": colour("#e9edf0")}}],
           "columnHeaders": [{"properties": {"fontColor": colour(MUTED)}}]}, frame("Net sales, broken down", "Pick what to break it down by on the right", "Net sales now and a year before, with the change"))
    q = p.visuals["products_breakdowntable"]["visual"]["query"]["queryState"]["Rows"]
    q["fieldParameters"] = [{"parameterExpr": field("Break down by.Break down by"), "index": 0, "length": 1}]
    return p


def what_if():
    p = Page("scenario", "Scenario")
    p.top("Headline 5", "Move a slider to see the effect on the chosen half year.", {"value": ["Brighton"], "sync": "store"})
    for i, (n, ref, start, title) in enumerate([("discount", "Discount change.discount_points", 0, "Change in discount, points"), ("refund", "Refund change.refund_points", 0, "Change in refunds, points"),
                                                ("basket", "Basket change.basket_percent", 0, "Change in basket size, %"), ("loss", "Order loss.loss_percent", 1, "Orders lost per point of discount removed, %")]):
        p.slider(n, (28, 120 + i * 112, 320, 110), ref, start, title)
    p.add("note", "textbox", (28, 574, 320, 130), objects={"general": [{"properties": {"paragraphs": [{"textRuns": [{"value": t, "textStyle": {"fontSize": "9pt", "color": MUTED}}]} for t in (
        "The last slider is an assumption, not something measured. Cutting discounts can lose customers, and the answer depends on how many.", "Refunded goods count as a full loss of the refund, with no resale value.")]}}]}, container=frame(alt="What the scenario assumes"))
    p.deneb("result", (390, 118, 862, 270), ["Net sales", "Scenario net sales", "Profit after refunds", "Scenario profit", "Target"], specs.scenario(), "Actual and scenario", "Same scale for both measures", "Headline 5")
    p.deneb("grid", (390, 404, 862, 290), ["Grid discount.grid_points", "Grid loss.grid_loss", "Scenario grid"], specs.grid(), "Change in profit for other discount levels",
            "Uses the basket and refund sliders. Orange loses money compared with today", "Table of the change in profit for each discount cut and each share of orders lost")
    return p


def tip():
    p = Page("storetip", "Store tooltip", 420, 310, type="Tooltip", visibility="HiddenInViewMode", pageBinding={"name": "storetipbinding", "type": "Tooltip", "parameters": []})
    p.page["displayOption"] = "ActualSize"
    p.deneb("gap", (8, 6, 404, 298), GAP, specs.waterfall(), "Headline 2", None, "Headline 2", filters=[keep("tipsteps", "Step.chart", ["gap"])])
    return p


def files(model_id):
    pages = [performance(), variance(), diagnosis(), products(), what_if(), tip()]
    at = {"visual": "2.15.0", "report": "3.4.0", "page": "2.3.1"}
    out = {
        "definition.pbir": {"$schema": f"{BASE}/definitionProperties/2.0.0/schema.json", "version": "4.0", "datasetReference": {"byConnection": {"connectionString": f"semanticmodelid={model_id}"}}},
        "definition/version.json": {"$schema": f"{BASE}/definition/versionMetadata/1.0.0/schema.json", "version": "2.0.0"},
        "definition/report.json": {
            "$schema": f"{BASE}/definition/report/3.4.0/schema.json", "publicCustomVisuals": [DENEB],
            "themeCollection": {"baseTheme": {"name": "Fluent2-CY26SU11", "reportVersionAtImport": at, "type": "SharedResources"}, "customTheme": {"name": "Meridian.json", "reportVersionAtImport": at, "type": "RegisteredResources"}},
            "resourcePackages": [{"name": "SharedResources", "type": "SharedResources", "items": [{"name": "Fluent2-CY26SU11", "path": "BaseThemes/Fluent2-CY26SU11.json", "type": "BaseTheme"}]},
                                 {"name": "RegisteredResources", "type": "RegisteredResources", "items": [{"name": "Meridian.json", "path": "Meridian.json", "type": "CustomTheme"}]}],
            "objects": {"outspacePane": [{"properties": {"expanded": lit(False), "visible": lit(False)}}]},
            "settings": {"useStylableVisualContainerHeader": True, "exportDataMode": "AllowSummarized", "defaultDrillFilterOtherVisuals": True, "allowChangeFilterTypes": True, "useEnhancedTooltips": True}},
        "definition/pages/pages.json": {"$schema": f"{BASE}/definition/pagesMetadata/1.1.0/schema.json", "pageOrder": [p.name for p in pages], "activePageName": pages[0].name},
        "StaticResources/SharedResources/BaseThemes/Fluent2-CY26SU11.json": (HERE / "Fluent2-CY26SU11.json").read_bytes(),
        "StaticResources/RegisteredResources/Meridian.json": (HERE / "theme.json").read_bytes()}
    out.update(bookmarks())
    for p in pages:
        out.update(p.files())
    return out


def definition(model_id):
    return {"format": "PBIR", "parts": parts(files(model_id))}
