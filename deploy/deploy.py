"""Creates the workspace, loads the tables, and publishes the semantic model and the report. Safe to run again.

Run it from any Fabric notebook on a capacity:

    import requests
    exec(requests.get("https://raw.githubusercontent.com/isaactony/meridian-report-design/main/deploy/deploy.py").text)
    deploy()

Items are matched by name.
"""
import io
import sys
import tarfile
import tempfile
import time
from pathlib import Path

import requests

REPO = "isaactony/meridian-report-design"
WORKSPACE, LAKEHOUSE = "Meridian Report Design", "lh_report"
MODEL, REPORT = "Store Performance Model", "Store Performance"


def names(client, url):
    return {i["displayName"]: i["id"] for i in client.get(url).json()["value"]}


def finish(client, r, what):
    """Waits for a long-running Fabric call and raises with its message if it failed."""
    if r.status_code >= 300:
        raise RuntimeError(f"{what}: HTTP {r.status_code} {r.text[:1500]}")
    for _ in range(80):
        state = client.get(r.headers["Location"]).json() if r.status_code == 202 else {"status": "Succeeded"}
        if state.get("status") == "Failed":
            raise RuntimeError(f"{what}: {state.get('error')}")
        if state.get("status") == "Succeeded":
            return
        time.sleep(2)
    raise TimeoutError(what)


def ensure(client, url, name, body=None, extra=None):
    """Creates the item, or updates its definition when it exists already."""
    found = names(client, url).get(name)
    if found and body:
        finish(client, client.post(f"{url}/{found}/updateDefinition", json={"definition": body}), name)
    elif not found:
        finish(client, client.post(url, json={"displayName": name, **({"definition": body} if body else {}), **(extra or {})}), name)
    for _ in range(40):
        if name in names(client, url):
            return names(client, url)[name]
        time.sleep(2)
    raise TimeoutError(name)


def download(ref):
    r = requests.get(f"https://codeload.github.com/{REPO}/tar.gz/{ref}", timeout=60)
    r.raise_for_status()
    folder = tempfile.mkdtemp()
    with tarfile.open(fileobj=io.BytesIO(r.content)) as t:
        t.extractall(folder, filter="data")
    root = next(Path(folder).iterdir())
    for m in [m for m in sys.modules if m.split(".")[0] in ("model", "report")]:
        del sys.modules[m]
    sys.path.insert(0, str(root))
    return root


def load_tables(spark, root, tables):
    import pandas as pd
    for source in sorted((root / "data").glob("*.parquet")):
        df = pd.read_parquet(source)
        spark.createDataFrame(df).coalesce(1).write.format("delta").mode("overwrite").option("overwriteSchema", "true").save(f"{tables}/{source.stem}")
        got = spark.read.format("delta").load(f"{tables}/{source.stem}").count()
        if got != len(df):
            raise RuntimeError(f"{source.stem}: {got} rows loaded, the file has {len(df)}")


def deploy(ref="main", data=True, report=True):
    import sempy.fabric as fabric
    client, root = fabric.FabricRestClient(), download(ref)
    if WORKSPACE not in names(client, "/v1/workspaces"):
        capacity = client.get(f"/v1/workspaces/{fabric.get_workspace_id()}").json()["capacityId"]
        client.post("/v1/workspaces", json={"displayName": WORKSPACE, "capacityId": capacity})
    ws = ensure(client, "/v1/workspaces", WORKSPACE)
    base = f"/v1/workspaces/{ws}"
    lake = ensure(client, f"{base}/lakehouses", LAKEHOUSE)
    if data:
        load_tables(spark, root, f"abfss://{ws}@onelake.dfs.fabric.microsoft.com/{lake}/Tables")
    from model.build import definition
    model = ensure(client, f"{base}/semanticModels", MODEL, definition(f"https://onelake.dfs.fabric.microsoft.com/{ws}/{lake}"))
    fabric.refresh_dataset(MODEL, workspace=ws)
    if not report:
        return {"workspace": ws, "model": model}
    from report.build import definition as pages
    return {"workspace": ws, "model": model, "report": ensure(client, f"{base}/reports", REPORT, pages(model))}
