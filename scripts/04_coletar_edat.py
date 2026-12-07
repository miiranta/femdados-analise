import csv
import json
import sys
import time
import urllib.request
from pathlib import Path

DASH_UUID = "510f2bb2-2190-4410-b560-032d37a0d615"
TOKEN_URL = "https://api.dados.unicamp.br/superset/fetchOpenAccessGuestToken/" + DASH_UUID
SUPERSET = "https://indicadores.dados.unicamp.br"
UA = "Mozilla/5.0 (X11; Linux x86_64) pesquisa-academica"
HDR = {"User-Agent": UA, "Origin": "https://publico.edat.unicamp.br", "Referer": "https://publico.edat.unicamp.br/"}

def http(url, data=None, token=None):
    h = dict(HDR, **({"X-GuestToken": token} if token else {}))
    body = None
    if data is not None:
        body = json.dumps(data).encode()
        h["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=body, headers=h, method="POST" if data is not None else "GET")
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read().decode())

def token():
    return http(TOKEN_URL, data={})["token"]

def query_context(chart, dashboard_id):
    fd = dict(chart["form_data"])
    filters, where = [], []
    for f in fd.get("adhoc_filters", []):
        if f.get("operator") == "TEMPORAL_RANGE" and f.get("comparator") == "No filter":
            continue
        if f.get("expressionType") == "SQL":
            where.append(f"({f['sqlExpression']})")
        else:
            filters.append({"col": f["subject"], "op": f["operator"], "val": f.get("comparator")})
    viz = fd.get("viz_type")
    if viz == "pivot_table_v2":
        columns = (fd.get("groupbyRows") or []) + (fd.get("groupbyColumns") or [])
    elif viz.startswith("echarts") or viz.endswith("_bar"):
        columns = ([dict(fd["x_axis"], columnType="BASE_AXIS")] if isinstance(fd.get("x_axis"), dict) else
                   ([fd["x_axis"]] if fd.get("x_axis") else [])) + (fd.get("groupby") or [])
    else:
        columns = fd.get("groupby") or []
    metrics = fd.get("metrics") or ([fd["metric"]] if fd.get("metric") else [])
    ds_id = int(str(fd["datasource"]).split("__")[0])
    fd.update({"dashboardId": int(dashboard_id), "slice_id": chart["id"]})
    return {
        "datasource": {"id": ds_id, "type": "table"},
        "force": False,
        "queries": [{
            "filters": filters, "extras": {"having": "", "where": " AND ".join(where)},
            "applied_time_extras": {}, "columns": columns, "metrics": metrics, "orderby": [],
            "annotation_layers": [], "row_limit": fd.get("row_limit") or 10000, "series_limit": 0,
            "order_desc": True, "url_params": {}, "custom_params": {}, "custom_form_data": {},
        }],
        "form_data": fd, "result_format": "json", "result_type": "full",
    }

def main(pasta: Path, ids):
    (pasta / "bruto").mkdir(parents=True, exist_ok=True)
    (pasta / "tabelas").mkdir(parents=True, exist_ok=True)
    tk = token()
    emb = http(f"{SUPERSET}/api/v1/embedded_dashboard/{DASH_UUID}", token=tk)["result"]
    dash_id = emb["dashboard_id"]
    charts = http(f"{SUPERSET}/api/v1/dashboard/{dash_id}/charts", token=tk)["result"]
    defs = [{"id": c["id"], "titulo": c["slice_name"], "tipo": c["form_data"].get("viz_type"),
             "metricas": c["form_data"].get("metrics") or [c["form_data"].get("metric")],
             "filtros": c["form_data"].get("adhoc_filters")} for c in charts]
    (pasta / "definicoes_graficos.json").write_text(json.dumps(defs, ensure_ascii=False, indent=1), encoding="utf-8")
    for c in charts:
        if ids and str(c["id"]) not in ids:
            continue
        try:
            res = http(f"{SUPERSET}/api/v1/chart/data", data=query_context(c, dash_id), token=tk)
        except urllib.error.HTTPError as e:
            print(c["id"], c["slice_name"], "ERRO", e.code, e.read()[:300])
            continue
        (pasta / "bruto" / f"grafico_{c['id']}.json").write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
        rows = res["result"][0]["data"]
        if rows:
            with open(pasta / "tabelas" / f"grafico_{c['id']}.csv", "w", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, fieldnames=list(rows[0]))
                w.writeheader()
                w.writerows(rows)
        print(c["id"], c["slice_name"], "->", len(rows), "linhas", flush=True)
        time.sleep(1)

if __name__ == "__main__":
    main(Path(sys.argv[1]), set(sys.argv[2:]))
