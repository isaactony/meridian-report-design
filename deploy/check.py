"""Asks the published model for the figures and compares them with the separate pandas calculation in data/expected.json."""
import json
import re
from concurrent.futures import ThreadPoolExecutor

PERIOD = "TREATAS ( {\"H2 2025\"}, 'Calendar'[period] )"


def check(root, model, workspace):
    import sempy.fabric as fabric

    from model.measures import M
    expected = json.loads((root / "data" / "expected.json").read_text())

    def ask(dax):
        try:
            return fabric.evaluate_dax(model, dax, workspace=workspace)
        except Exception as e:
            return "ERROR " + re.sub(r"^.*?AdomdCommandActivityId: '[^']*'", "", " ".join(str(e).split()))[:400]
    period = PERIOD
    bad, problems = 0, []
    with ThreadPoolExecutor(6) as pool:                  # does every measure calculate at all?
        for name, got in zip(M, pool.map(lambda n: ask(f'EVALUATE SUMMARIZECOLUMNS ( Store[store], {period}, "v", [{n}] )'), M)):
            if isinstance(got, str):
                bad += 1
                problems.append(f"{name}: {got[:260]}")
    wanted = list(next(iter(expected["stores"].values())))
    cols = ", ".join(f'"{n}", [{n}]' for n in wanted)
    got = ask(f"EVALUATE SUMMARIZECOLUMNS ( Store[store], {period}, {cols} )")
    if isinstance(got, str):
        print("\n".join(problems), got)
        return
    got.columns = ["store"] + wanted
    got = got.set_index("store")
    for store, want in expected["stores"].items():
        for n, v in want.items():
            if abs(float(got.loc[store, n]) - v) > max(1.0 if abs(v) > 20 else 0.002, 0):
                bad += 1
                problems.append(f"{store} {n}: {got.loc[store, n]} should be {v}")
    for n, v in expected["all"].items():
        g = float(ask(f'EVALUATE CALCULATETABLE ( ROW ( "v", [{n}] ), {period} )').iloc[0, 0])
        if abs(g - v) > 2:
            bad += 1
            problems.append(f"all {n}: {g} should be {v}")
    for a, b, _, lift in expected["pairs"]:
        g = float(ask(f"EVALUATE CALCULATETABLE ( ROW ( \"v\", [Pair lift] ), 'Pair A'[subcategory_a] = \"{a}\", 'Pair B'[subcategory_b] = \"{b}\" )").iloc[0, 0])
        if abs(g - lift) > 0.01:
            bad += 1
            problems.append(f"pair {a}, {b}: {g} should be {lift}")
    print("\n".join(problems[:40]))
    print(len(M), "measures,", len(expected["stores"]) * len(wanted), "store figures checked,", bad, "problems")
    return got
