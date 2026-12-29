"""Builds the report's tables as parquet files from the generated Meridian data plus the stated patterns in scenario.py."""
from pathlib import Path

import numpy as np
import pandas as pd
from scenario import f, p, r, s, t

OUT = Path(__file__).parent
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def save(name, df):
    df = df.reset_index(drop=True)
    for c in df.columns:
        if str(df[c].dtype).startswith("datetime"):
            df[c] = df[c].dt.date
    df.to_parquet(OUT / f"{name}.parquet", index=False)
    print(f"{name:<16}{len(df):>8,}")


store = pd.DataFrame({"store_id": s.store_id, "store": s.store_name.str.replace("Meridian ", ""), "region": s.region, "channel": s.channel})
save("store", store)
save("compare_store", store[["store_id", "store"]].rename(columns={"store_id": "compare_id", "store": "compare_store"}))
save("product", p[["product_id", "product_name", "category", "subcategory", "brand", "list_price"]])
for side in "ab":
    save(f"pair_{side}", pd.DataFrame({f"subcategory_{side}": sorted(p.subcategory.unique())}))

d = pd.DataFrame({"date": pd.date_range("2023-01-01", "2025-12-31")})
half = np.where(d.date.dt.month > 6, 2, 1)
d["period"] = "H" + pd.Series(half).astype(str) + " " + d.date.dt.year.astype(str)
d["period_sort"] = d.date.dt.year * 10 + half
d["month_start"] = d.date.dt.to_period("M").dt.start_time
d["week_start"] = d.date - pd.to_timedelta(d.date.dt.day_of_week, "D")
d["weekday_sort"] = d.date.dt.day_of_week + 1
d["weekday"] = d.date.dt.day_of_week.map(dict(enumerate(DAYS)))
save("calendar", d)

sales = f.merge(p[["product_id", "list_price"]], on="product_id")
save("sales", pd.DataFrame({
    "order_id": sales.order_id, "date": sales.date, "store_id": sales.store_id, "product_id": sales.product_id, "quantity": sales.quantity.astype("int64"),
    "list_value": (sales.quantity * sales.list_price).round(2), "gross_sales": sales.gross.round(2), "discount": sales.da.round(2),
    "net_sales": sales.net.round(2), "profit_amount": sales.gp.round(2)}).sort_values(["date", "order_id"]))
sold = f.drop_duplicates("order_id").set_index("order_id").date
back = r[r.order_id.isin(sold.index)]
save("returns", pd.DataFrame({"order_id": back.order_id, "product_id": back.product_id, "store_id": back.store_id, "sale_date": back.order_id.map(sold),
                              "return_date": back.date, "reason": back.return_reason, "quantity": back.q.astype("int64"), "refund": back.refund.round(2)}))
save("targets", pd.DataFrame({"store_id": t.store_id, "month_start": t.month.dt.start_time, "target": t.target}))

# Small tables that are not related to anything: they give charts their rows and sliders their values
save("step", pd.DataFrame([("gap", 1, "Baseline"), ("gap", 2, "Orders"), ("gap", 3, "Basket size"), ("gap", 4, "Discount"), ("gap", 5, "Net sales"),
                           ("mix", 1, "Last year"), ("mix", 2, "Volume"), ("mix", 3, "Mix"), ("mix", 4, "Discount"), ("mix", 5, "This year")],
                          columns=["chart", "step_sort", "step"]))
save("metric", pd.DataFrame([(1, "Of target", 1), (2, "Orders on last year", 1), (3, "Gross basket", 1), (4, "Discount", -1), (5, "Refunded", -1), (6, "Margin", 1)],
                            columns=["metric_sort", "metric", "good_direction"]))
save("basis", pd.DataFrame({"compare_with": ["Target", "Last year"], "basis_sort": [1, 2]}))
save("discount_change", pd.DataFrame({"discount_points": range(-30, 11)}))
save("refund_change", pd.DataFrame({"refund_points": range(-15, 11)}))
save("basket_change", pd.DataFrame({"basket_percent": range(-20, 41)}))
save("order_loss", pd.DataFrame({"loss_percent": np.arange(0, 4.01, .1).round(1)}))
save("grid_discount", pd.DataFrame({"grid_points": [0, -5, -10, -15, -20, -25]}))
save("grid_loss", pd.DataFrame({"grid_loss": [0.0, 1.0, 2.0, 3.0, 4.0]}))
