"""The Vega-Lite charts that Deneb draws. Field names are the names in the model."""
HOT, INK, DARK, BAR, MUTED, GRID = "#c2410c", "#1b2733", "#3d4f5f", "#8fa1b0", "#5d6b78", "#dfe4e8"
FONT = "Segoe UI, wf_segoe-ui_normal, Helvetica Neue, Helvetica, Arial, sans-serif"
CONFIG = {"view": {"stroke": None}, "font": FONT, "background": None, "text": {"font": FONT, "fontSize": 12, "color": INK}, "title": {"font": FONT},
          "axis": {"labelFont": FONT, "titleFont": FONT, "labelFontSize": 12, "labelColor": MUTED, "titleFontSize": 12, "titleColor": MUTED, "titleFontWeight": "normal", "grid": False, "domain": False, "ticks": False}}


def money(v, plus=False):
    """A Vega expression that writes -55465 as −£55k."""
    a = f"abs({v})"
    sign = f"({v} <= -0.5 ? '−' : {v} < 0.5 ? '' : '{'+' if plus else ''}')"
    return f"{sign} + '£' + ({a} >= 1e6 ? format({a} / 1e6, '.2f') + 'm' : {a} >= 1e3 ? format({a} / 1e3, {a} < 1e4 ? '.1f' : '.0f') + 'k' : format({a}, '.0f'))"


def calc(**k):
    return [{"calculate": v, "as": n} for n, v in k.items()]


def chart(**k):
    return {"data": {"name": "dataset"}, "width": "container", "height": "container", "autosize": {"type": "fit", "contains": "padding"}, **k}


def q(field, **k):
    return {"field": field, "type": "quantitative", **k}


def o(field, **k):
    return {"field": field, "type": "ordinal", **k}


def when(test, yes, no):
    return {"condition": {"test": test, "value": yes}, "value": no}


def waterfall(cut=True):
    end = "datum.step_sort == 1 || datum.step_sort == 5"
    base = "max(0, datum.lo - (datum.hi - datum.lo) * 0.5)" if cut else "0"
    x = o("step_sort", axis=None, scale={"paddingInner": 0.28, "paddingOuter": 0.14})
    y = {"axis": None, "scale": {"nice": False}}
    return chart(
        transform=calc(value="datum['Step value']", total=end, move="datum.step_sort == 5 ? 0 : datum['Step value']") + [
            {"window": [{"op": "sum", "field": "move", "as": "run"}], "sort": [{"field": "step_sort"}]}] + calc(
            a="datum.total ? datum.value : datum.run", b="datum.total ? datum.value : datum.run - datum.move", step="datum.total ? 0 : datum.value") + [
            {"joinaggregate": [{"op": "min", "field": "a", "as": "lo"}, {"op": "max", "field": "a", "as": "hi"}, {"op": "min", "field": "step", "as": "worst"}]}] + calc(base=base) + calc(
            top="max(datum.a, datum.b) - datum.base", bottom="datum.total ? 0 : min(datum.a, datum.b) - datum.base", level="datum.a - datum.base",
            kind="datum.total ? 'total' : datum.value < 0 && datum.value == datum.worst ? 'worst' : 'step'",
            words=f"datum.total ? {money('datum.value')} : {money('datum.value', True)}") + [
            {"window": [{"op": "lead", "field": "step_sort", "as": "next"}], "sort": [{"field": "step_sort"}]}],
        layer=[
            {"transform": [{"filter": "datum.next != null"}], "mark": {"type": "rule", "color": "#9aa7b1"}, "encoding": {"x": x, "x2": {"field": "next"}, "y": q("level", **y)}},
            {"mark": {"type": "bar"}, "encoding": {"x": x, "y": q("top", **y), "y2": {"field": "bottom"},
                                                   "color": {"field": "kind", "type": "nominal", "legend": None, "scale": {"domain": ["total", "worst", "step"], "range": [DARK, HOT, BAR]}},
                                                   "tooltip": [{"field": "Step name", "title": "Step"}, q("Step value", title="Amount", format=",.0f")]}},
            {"mark": {"type": "text", "dy": -9}, "encoding": {"x": x, "y": q("top", **y), "text": {"field": "words"}, "color": when("datum.kind == 'worst'", HOT, INK)}},
            {"mark": {"type": "text", "dy": 14, "color": MUTED, "baseline": "middle"}, "encoding": {"x": x, "y": {"datum": 0, "type": "quantitative", **y}, "text": {"field": "Step name"}}}])


def drivers():
    names = {2: "Orders", 3: "Basket size", 4: "Discount"}
    y = {"field": "compare_store", "type": "nominal", "sort": {"field": "Gap of each store", "op": "min", "order": "ascending"}, "title": None}
    here = "datum['Is this store'] == 1"
    return {"data": {"name": "dataset"}, "transform": [{"filter": "datum.compare_store != 'Online' && isValid(datum['Step value of each store'])"},
                                                       {"joinaggregate": [{"op": "min", "field": "Step value of each store", "as": "worst"}], "groupby": ["compare_store"]}],
            "hconcat": [{"width": 128, "height": 420, "title": {"text": n, "fontSize": 12, "fontWeight": "normal", "color": MUTED},
                         "transform": [{"filter": f"datum.step_sort == {i}"}], "mark": {"type": "bar", "height": 14},
                         "encoding": {"y": {**y, "axis": {"labelPadding": 8, "labelLimit": 110} if i == 2 else None},
                                      "x": q("Step value of each store", title=None, axis={"labels": False, "grid": True, "values": [0], "gridColor": "#9aa7b1"}),
                                      "color": {"condition": [{"test": f"{here} && datum['Step value of each store'] < 0 && datum['Step value of each store'] == datum.worst", "value": HOT},
                                                              {"test": here, "value": DARK}], "value": "#c5ced5"},
                                      "tooltip": [{"field": "compare_store", "title": "Store"}, q("Step value of each store", title=n, format=",.0f")]}} for i, n in names.items()],
            "resolve": {"scale": {"x": "shared", "y": "shared"}}, "spacing": 14}


def control():
    x = {"field": "month_start", "type": "temporal", "title": None, "axis": {"format": "%b %Y", "tickCount": 6}}
    y = {"title": None, "scale": {"domain": [0.45, 1.3], "clamp": True}, "axis": {"format": ".0%", "values": [0.5, 0.75, 1, 1.25]}}
    low = "datum['Of target'] < datum['Lower limit']"
    first = [{"aggregate": [{"op": "min", "field": "month_start", "as": "month_start"}, {"op": "max", "field": "Lower limit", "as": "low"}, {"op": "max", "field": "Upper limit", "as": "high"}]}]

    def note(f, words, dy):
        return {"transform": first + calc(words=f"'{words} ' + format(datum.{f}, '.0%')"), "mark": {"type": "text", "align": "left", "dx": 4, "dy": dy, "color": MUTED},
                "encoding": {"x": x, "y": q(f, **y), "text": {"field": "words"}}}
    return chart(transform=[{"filter": "isValid(datum['Of target'])"}], layer=[
        {"mark": {"type": "area", "color": "#eef1f3"}, "encoding": {"x": x, "y": q("Lower limit", **y), "y2": {"field": "Upper limit"}}},
        {"mark": {"type": "line", "color": "#9aa7b1", "strokeWidth": 1}, "encoding": {"x": x, "y": q("Normal share", **y)}},
        note("high", "Upper limit", -8), note("low", "Lower limit", 11),
        {"mark": {"type": "line", "color": INK, "strokeWidth": 1.6}, "encoding": {"x": x, "y": q("Of target", **y)}},
        {"mark": {"type": "point", "filled": True, "opacity": 1}, "encoding": {
            "x": x, "y": q("Of target", **y), "size": when(low, 80, 22), "color": when(low, HOT, INK),
            "tooltip": [{"field": "month_start", "type": "temporal", "format": "%b %Y", "title": "Month"}, q("Of target", format=".0%")]}}])


def heatmap():
    day = {"title": None, "sort": "ascending", "axis": {"labelExpr": "['Mon','Tue','Wed','Thu','Fri','Sat','Sun'][datum.value - 1]", "labelPadding": 6}}
    return {"data": {"name": "dataset"}, "spacing": 8, "resolve": {"scale": {"y": "shared"}}, "hconcat": [
        {"width": 500, "height": 140, "mark": {"type": "rect"}, "encoding": {
            "x": o("week_start", timeUnit="yearmonthdate", title=None, scale={"padding": 0.08}, axis={"format": "%d %b", "labelAngle": 0, "labelOverlap": "greedy", "labelSeparation": 60}),
            "y": o("weekday_sort", **day, scale={"padding": 0.08}), "color": q("Orders", legend=None, scale={"range": ["#f3f5f7", "#263e54"], "zero": True}),
            "tooltip": [{"field": "week_start", "type": "temporal", "format": "%d %b %Y", "title": "Week of"}, q("Orders")]}},
        {"width": 60, "height": 140, "transform": [{"aggregate": [{"op": "sum", "field": "Orders", "as": "now"}, {"op": "sum", "field": "Orders 52 weeks earlier", "as": "before"}], "groupby": ["weekday_sort"]}]
         + calc(change="datum.now / datum.before - 1") + calc(words="(datum.change < 0 ? '−' : '+') + format(abs(datum.change), '.0%')"),
         "mark": {"type": "text", "align": "right", "dx": 26}, "encoding": {"y": o("weekday_sort", axis=None), "text": {"field": "words"}, "color": when("datum.change < -0.3", HOT, INK)}}]}


def peers():
    y = {"field": "metric", "type": "nominal", "sort": {"field": "metric_sort", "op": "min"}, "title": None, "axis": {"labelColor": INK, "labelPadding": 24, "labelLimit": 160}}
    x = {"axis": None, "scale": {"domain": [-0.06, 1.06]}}
    me = "datum['Is this store'] == 1"
    return chart(transform=[{"filter": "isValid(datum['Similar store value'])"}] + calc(v="datum['Similar store value']", other=f"{me} ? null : datum['Similar store value']") + [
        {"joinaggregate": [{"op": "min", "field": "v", "as": "lo"}, {"op": "max", "field": "v", "as": "hi"}, {"op": "min", "field": "other", "as": "olo"}, {"op": "max", "field": "other", "as": "ohi"}], "groupby": ["metric"]}]
        + calc(at="datum.hi == datum.lo ? 0.5 : (datum.v - datum.lo) / (datum.hi - datum.lo)", worse="datum.good_direction > 0 ? datum.v < datum.olo - 0.5 * (datum.ohi - datum.olo) : datum.v > datum.ohi + 0.5 * (datum.ohi - datum.olo)"),
        layer=[
            {"mark": {"type": "rule", "color": GRID, "strokeWidth": 2}, "encoding": {"y": y, "x": {"datum": 0, "type": "quantitative", **x}, "x2": {"datum": 1}}},
            {"transform": [{"filter": f"!({me})"}], "mark": {"type": "point", "filled": True, "size": 80, "color": "#aab7c1", "opacity": 1},
             "encoding": {"y": y, "x": q("at", **x), "tooltip": [{"field": "compare_store", "title": "Store"}, {"field": "metric", "title": "Measure"}, {"field": "Similar store label", "title": "Value"}]}},
            {"transform": [{"filter": me}], "mark": {"type": "point", "filled": True, "size": 160, "opacity": 1}, "encoding": {"y": y, "x": q("at", **x), "color": when("datum.worse", HOT, INK)}},
            {"transform": [{"filter": me}], "mark": {"type": "text", "dy": -15}, "encoding": {"y": y, "x": q("at", **x), "text": {"field": "Similar store label"}, "color": when("datum.worse", HOT, INK)}}])


def pareto():
    x = {"title": "Products, best selling first", "axis": {"labels": False, "domain": True, "domainColor": "#9aa7b1", "titleAnchor": "start"}, "scale": {"nice": False}}
    y = {"title": None, "axis": {"format": ".0%", "values": [0, 0.5, 1]}, "scale": {"domain": [0, 1]}}
    return chart(transform=[
        {"filter": "datum['Net sales'] > 0"}, {"window": [{"op": "sum", "field": "Net sales", "as": "run"}, {"op": "row_number", "as": "n"}], "sort": [{"field": "Net sales", "order": "descending"}]},
        {"joinaggregate": [{"op": "sum", "field": "Net sales", "as": "all"}, {"op": "count", "as": "products"}]}] + calc(share="datum.run / datum.all") + calc(before="datum.share - datum['Net sales'] / datum.all"),
        layer=[
            {"transform": [{"filter": "datum.before < 0.8"}], "mark": {"type": "area", "color": "#dce3e8"}, "encoding": {"x": q("n", **x), "y": q("share", **y)}},
            {"mark": {"type": "line", "color": INK, "strokeWidth": 2}, "encoding": {"x": q("n", **x), "y": q("share", **y), "tooltip": [{"field": "product_name", "title": "Product"}, q("Net sales", format=",.0f"), q("share", title="Running share", format=".0%")]}},
            {"transform": [{"filter": "datum.before < 0.8 && datum.share >= 0.8"}], "mark": {"type": "rule", "strokeDash": [3, 3], "color": INK}, "encoding": {"x": q("n", **x), "y": q("share", **y), "y2": {"datum": 0}}},
            {"transform": [{"filter": "datum.before < 0.8 && datum.share >= 0.8"}] + calc(words="datum.n + ' of ' + datum.products + ' products bring in 80% of sales'"),
             "mark": {"type": "text", "align": "left", "dx": 10, "dy": 30}, "encoding": {"x": q("n", **x), "y": q("share", **y), "text": {"field": "words"}}}])


def pairs():
    x = {"field": "subcategory_a", "type": "nominal", "axis": None, "scale": {"padding": 0.08}}
    y = {"field": "subcategory_b", "type": "nominal", "title": None, "axis": {"labelLimit": 170, "labelPadding": 6}, "scale": {"padding": 0.08}}
    hot = [{"filter": "datum['Pair lift'] > 1.5"}]
    return chart(transform=[{"filter": "isValid(datum['Pair lift'])"}], layer=[
        {"mark": {"type": "rect"}, "encoding": {"x": x, "y": y, "color": {"condition": {"test": "datum['Pair lift'] > 1.5", "value": HOT}, "field": "Pair lift", "type": "quantitative", "legend": None,
                                                                                   "scale": {"domain": [0.6, 1.5], "range": ["#f6f7f8", "#9fb0bd"], "clamp": True}},
                                                "tooltip": [{"field": "subcategory_a", "title": "One"}, {"field": "subcategory_b", "title": "Other"}, q("Pair lift", title="Times chance", format=".1f")]}},
        *[{"transform": hot + [{"filter": f"datum.subcategory_a {side} 'M'"}] + calc(words="'with ' + datum.subcategory_a + ', ' + format(datum['Pair lift'], '.1f') + '×'"),
           "mark": {"type": "text", "align": align, "dx": dx, "color": HOT, "fontWeight": 600}, "encoding": {"x": x, "y": y, "text": {"field": "words"}}} for side, align, dx in (("<", "left", 17), (">", "right", -17))]])


def scenario():
    pick = [("Net sales", "Net sales", "actual"), ("Scenario net sales", "Net sales", "scenario"), ("Profit after refunds", "Profit after refunds", "actual"), ("Scenario profit", "Profit after refunds", "scenario")]
    row = " : ".join(f"datum.key == '{k}' ? '{m}'" for k, m, _ in pick) + " : null"
    who = " : ".join(f"datum.key == '{k}' ? '{w}'" for k, _, w in pick) + " : null"
    y = {"field": "row", "type": "nominal", "sort": ["Net sales", "Profit after refunds"], "title": None, "axis": {"labelColor": INK, "labelLimit": 150, "labelPadding": 8}, "scale": {"paddingInner": 0.45, "paddingOuter": 0.2}}
    off = {"field": "who", "type": "nominal", "sort": ["actual", "scenario"], "scale": {"paddingInner": 0.12}}
    x = {"axis": None, "stack": None}
    return chart(transform=[{"calculate": "datum.Target", "as": "goal"}, {"fold": [k for k, _, _ in pick], "as": ["key", "value"]}] + calc(row=row, who=who, bar="max(0, datum.value)") + calc(words=money("datum.value") + " + ' ' + datum.who"),
                 layer=[
        {"mark": "bar", "encoding": {"y": y, "yOffset": off, "x": q("bar", **x), "color": {"field": "who", "type": "nominal", "legend": None, "scale": {"domain": ["actual", "scenario"], "range": ["#c5ced5", INK]}}}},
        {"mark": {"type": "text", "align": "left", "dx": 7}, "encoding": {"y": y, "yOffset": off, "x": q("bar", **x), "text": {"field": "words"}}},
        {"transform": [{"filter": "datum.key == 'Net sales'"}], "mark": {"type": "tick", "color": HOT, "thickness": 2, "bandSize": 74}, "encoding": {"y": y, "x": q("goal", **x)}},
        {"transform": [{"filter": "datum.key == 'Net sales'"}] + calc(words="'Target ' + " + money("datum.goal")), "mark": {"type": "text", "dy": 50, "color": HOT, "fontWeight": 600}, "encoding": {"y": y, "x": q("goal", **x), "text": {"field": "words"}}}])


def grid():
    x = o("grid_points", sort="descending", title=None, scale={"padding": 0.03}, axis={"orient": "top", "labelAngle": 0, "labelExpr": "datum.value == 0 ? 'No change' : (datum.value < 0 ? '−' : '+') + abs(datum.value) + ' points'"})
    y = o("grid_loss", title=None, scale={"padding": 0.05}, axis={"labelExpr": "datum.value + '% lost per point'", "labelLimit": 150})
    v = "datum['Scenario grid']"
    return chart(transform=calc(size=f"abs({v})") + [{"joinaggregate": [{"op": "max", "field": "size", "as": "most"}]}]
                 + calc(tone=f"datum.most == 0 ? 0 : {v} / datum.most", words=money(v, True)), layer=[
        {"mark": "rect", "encoding": {"x": x, "y": y, "color": q("tone", legend=None, scale={"domain": [-1, 0, 1], "range": ["#e9a88e", "#f7f8f9", "#9fb0bd"], "interpolate": "rgb"})}},
        {"mark": "text", "encoding": {"x": x, "y": y, "text": {"field": "words"}, "color": {"value": INK}}}])
