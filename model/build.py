"""The semantic model as one definition: Direct Lake tables, relationships, measures, a field parameter and a calculation group."""
import base64
import json

from model.measures import M

S, D, I, N = "string", "dateTime", "int64", "double"
TABLES = {  # model table: (delta table, {column: type})
    "Store": ("store", {"store_id": S, "store": S, "region": S, "channel": S}),
    "Product": ("product", {"product_id": S, "product_name": S, "category": S, "subcategory": S, "brand": S, "list_price": N}),
    "Calendar": ("calendar", {"date": D, "period": S, "period_sort": I, "month_start": D, "week_start": D, "weekday_sort": I, "weekday": S}),
    "Sales": ("sales", {"order_id": S, "date": D, "store_id": S, "product_id": S, "quantity": I, "list_value": N, "gross_sales": N, "discount": N, "net_sales": N, "profit_amount": N}),
    "Returns": ("returns", {"order_id": S, "product_id": S, "store_id": S, "sale_date": D, "return_date": D, "reason": S, "quantity": I, "refund": N}),
    "Targets": ("targets", {"store_id": S, "month_start": D, "target": N}),
    "Compare store": ("compare_store", {"compare_id": S, "compare_store": S}),
    "Pair A": ("pair_a", {"subcategory_a": S}), "Pair B": ("pair_b", {"subcategory_b": S}),
    "Step": ("step", {"chart": S, "step_sort": I, "step": S}),
    "Metric": ("metric", {"metric_sort": I, "metric": S, "good_direction": I}),
    "Basis": ("basis", {"compare_with": S, "basis_sort": I}),
    "Discount change": ("discount_change", {"discount_points": I}), "Refund change": ("refund_change", {"refund_points": I}),
    "Basket change": ("basket_change", {"basket_percent": I}), "Order loss": ("order_loss", {"loss_percent": N}),
    "Grid discount": ("grid_discount", {"grid_points": I}), "Grid loss": ("grid_loss", {"grid_loss": N}),
}
SORT = {("Calendar", "period"): "period_sort", ("Calendar", "weekday"): "weekday_sort", ("Metric", "metric"): "metric_sort", ("Basis", "compare_with"): "basis_sort"}
HIDDEN = {"store_id", "product_id", "period_sort", "weekday_sort", "metric_sort", "basis_sort", "step_sort", "compare_id"}
LINKS = [("Sales", "store_id", "Store", "store_id"), ("Sales", "product_id", "Product", "product_id"), ("Sales", "date", "Calendar", "date"),
         ("Returns", "store_id", "Store", "store_id"), ("Returns", "product_id", "Product", "product_id"), ("Returns", "sale_date", "Calendar", "date"),
         ("Targets", "store_id", "Store", "store_id"), ("Targets", "month_start", "Calendar", "date")]
FIELDS = [("Category", "Product", "category"), ("Brand", "Product", "brand"), ("Region", "Store", "region"), ("Store", "Store", "store")]


def measure(name, m):
    out = {"name": name, "expression": m["dax"].splitlines(), "displayFolder": m["folder"]}
    if m["format"]:
        out["formatString"] = m["format"]
    if m["image"]:
        out["dataCategory"] = "ImageUrl"
    return out


def table(name):
    source, columns = TABLES[name]
    out = {"name": name, "columns": [], "partitions": [{"name": name, "mode": "directLake", "source": {"type": "entity", "entityName": source, "expressionSource": "Lake"}}]}
    for c, kind in columns.items():
        col = {"name": c, "dataType": kind, "sourceColumn": c, "summarizeBy": "none"}
        if kind == D:
            col["formatString"] = "dd mmm yyyy"
        if (name, c) in SORT:
            col["sortByColumn"] = SORT[name, c]
        if c in HIDDEN or name in ("Sales", "Targets"):
            col["isHidden"] = True
        out["columns"].append(col)
    if name == "Calendar":
        out["dataCategory"] = "Time"
        out["columns"][0]["isKey"] = True
    if name == "Sales":
        out["measures"] = [measure(n, m) for n, m in M.items()]
    return out


def field_parameter():
    rows = ",\n".join(f"""    ( "{label}", NAMEOF ( '{t}'[{c}] ), {i} )""" for i, (label, t, c) in enumerate(FIELDS))
    name = "Break down by"
    return {"name": name, "partitions": [{"name": name, "mode": "import", "source": {"type": "calculated", "expression": "{\n" + rows + "\n}"}}],
            "columns": [
                {"type": "calculatedTableColumn", "name": name, "dataType": S, "isNameInferred": False, "sourceColumn": "[Value1]", "sortByColumn": "Order", "summarizeBy": "none",
                 "relatedColumnDetails": {"groupByColumns": [{"groupingColumn": "Fields"}]}},
                {"type": "calculatedTableColumn", "name": "Fields", "dataType": S, "isNameInferred": False, "sourceColumn": "[Value2]", "sortByColumn": "Order", "isHidden": True, "summarizeBy": "none",
                 "extendedProperties": [{"type": "json", "name": "ParameterMetadata", "value": {"version": 3, "kind": 2}}]},
                {"type": "calculatedTableColumn", "name": "Order", "dataType": I, "isNameInferred": False, "sourceColumn": "[Value3]", "isHidden": True, "summarizeBy": "none"}]}


def calculation_group():
    before = "CALCULATE ( SELECTEDMEASURE (), SAMEPERIODLASTYEAR ( 'Calendar'[date] ) )"
    items = [("Now", "SELECTEDMEASURE ()", None), ("Year before", before, None), ("Change", f"SELECTEDMEASURE () - {before}", None),
             ("Change %", f"DIVIDE ( SELECTEDMEASURE () - {before}, {before} )", '"+0.0%;-0.0%;0.0%"')]
    out = []
    for i, (n, dax, fmt) in enumerate(items):
        item = {"name": n, "expression": dax, "ordinal": i}
        if fmt:
            item["formatStringDefinition"] = {"expression": fmt}
        out.append(item)
    return {"name": "Compare", "calculationGroup": {"precedence": 10, "calculationItems": out},
            "partitions": [{"name": "Compare", "mode": "import", "source": {"type": "calculationGroup"}}],
            "columns": [{"name": "Time", "dataType": S, "sourceColumn": "Name", "sortByColumn": "Ordinal", "summarizeBy": "none"},
                        {"name": "Ordinal", "dataType": I, "sourceColumn": "Ordinal", "isHidden": True, "summarizeBy": "none"}]}


def model(lake):
    """lake is the OneLake address of the lakehouse, https://onelake.dfs.fabric.microsoft.com/<workspace>/<lakehouse>."""
    return {"compatibilityLevel": 1604, "model": {
        "culture": "en-GB", "defaultPowerBIDataSourceVersion": "powerBI_V3", "discourageImplicitMeasures": True,
        "expressions": [{"name": "Lake", "kind": "m", "expression": f'let Source = AzureStorage.DataLake("{lake}", [HierarchicalNavigation=true]) in Source'}],
        "tables": [table(t) for t in TABLES] + [field_parameter(), calculation_group()],
        "relationships": [{"name": f"{a}_{b}_{c}", "fromTable": a, "fromColumn": b, "toTable": c, "toColumn": d} for a, b, c, d in LINKS]}}


def parts(files):
    return [{"path": p, "payloadType": "InlineBase64", "payload": base64.b64encode(v if isinstance(v, bytes) else json.dumps(v).encode()).decode()} for p, v in files.items()]


def definition(lake):
    return {"format": "TMSL", "parts": parts({"model.bim": model(lake), "definition.pbism": {"version": "4.0", "settings": {}}})}
