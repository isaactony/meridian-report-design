# Store performance report in Power BI and Microsoft Fabric

A report for the operations manager of a fictional retailer, Meridian Retail Co. It answers one chain of questions: which stores need attention, what caused the gap, is it unusual, what is happening with the products, and what would help. Each page starts with a sentence that a measure writes from the current figures.

![The first page, one row per store](images/performance.png)

The model, the report and the deployment are written as code. Nothing was placed by hand in the report editor.

## The pages

| Page | Question | How it answers |
|---|---|---|
| Performance | Which stores need attention? | One row per store with the gap, its largest cause, a 24-month trend and the change in rank |
| Variance | What caused the gap? | The gap split into orders, basket size and discount, for one store and for all shops on one scale |
| Diagnosis | Is it unusual, and since when? | A control chart, orders by weekday and week, four similar stores, and the reasons for refunds |
| Products | What changed in what we sell? | Volume, mix and discount, how concentrated sales are, and which products sell together |
| Scenario | What would help? | Four sliders, and a table of the profit for other discount levels |

Hovering over a store shows its gap on a small page of its own. Drill through opens the diagnosis for that store. Two bookmarks switch the first page between target and last year.

![The gap of Brighton, shown when hovering over the store](images/tooltip.png)

![Diagnosis of Bristol](images/diagnosis.png)

![Variance for Brighton](images/variance.png)

![Products](images/products.png)

![A scenario for Brighton with 15 points less discount](images/scenario.png)

## How the gap is split

The target is only an amount, so the report assumes that the planned basket and the planned discount are those of the same months a year earlier. The planned number of orders is what the target would then need.

- **Orders:** the difference in orders, at last year's basket and discount
- **Basket size:** the difference in basket, for the orders that came, at last year's discount
- **Discount:** the difference in discount, on what was sold

The three add up to the gap exactly. Refunds are shown separately, because the target does not include them.

The normal range of a store is its average share of target from January 2023 to June 2024, plus and minus three standard deviations estimated from the month-to-month changes.

## The data

All data is generated. The stores in the original data barely differed, so there was nothing to diagnose. `data/scenario.py` adds these patterns to a copy, with a fixed seed:

- Brighton sells everything at 25 percent off or more from July 2025.
- Bristol loses 65 percent of its weekend orders from September 2025.
- York loses 55 percent of the later lines of an order from August 2025.
- Norwich gets 60 percent of its Home & Kitchen lines back as damaged from July 2025.
- Portsmouth sells more add-ons from July 2025.
- Three pairs of product groups are bought together more often, in all stores.

The weak months of Birmingham were already in the original data.

## How it is built

| Path | What it holds |
|---|---|
| `data/` | the tables, the code that makes them, and `expected.json` with figures worked out separately in pandas |
| `model/` | a Direct Lake model with 75 measures, a field parameter and a calculation group |
| `report/build.py` | the pages in Power BI's PBIR format, with phone layouts and bookmarks |
| `report/specs.py` | the charts drawn with Deneb, in Vega-Lite |
| `deploy/` | creates everything in Fabric, and compares the published model with `expected.json` |
| `tests/` | checks that run without Fabric |

The small charts in the table are SVG images that measures write. The comparison of the published model with pandas covers 16 figures for each of 16 stores, and all of them match.

The tests check that every field and measure exists, that visuals do not overlap on the page or the phone, that each visual has alternative text and its own place in the tab order, and that text has enough contrast.

## Run it

In any Fabric notebook on a capacity:

```python
import requests
url = "https://raw.githubusercontent.com/isaactony/meridian-report-design/main/deploy/deploy.py"
exec(requests.get(url).text)
deploy()
```

This creates the workspace Meridian Report Design with a lakehouse, the model and the report. Deneb has to be allowed in the tenant, because it is a visual from AppSource.

```bash
pip install -r requirements-dev.txt
python -m pytest
```

## Limits

- The scenario is simple arithmetic. How many orders a lower discount would cost is an assumption that the reader sets, and not something the data shows.
- Refunded goods count as a full loss, with no resale value.
- Similar stores are the four with the closest sales a year earlier. Size of the shop or location would be a better basis, and the data has neither.
- Only Performance and Diagnosis have a phone layout.
- It has not been tested with a screen reader.

The first version of this retailer's data is in [meridian-retail-fabri](https://github.com/isaactony/meridian-retail-fabri).
