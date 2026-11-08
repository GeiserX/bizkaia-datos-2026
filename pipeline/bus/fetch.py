"""Download every raw input of the Bizkaibus pipeline from its source and log it in data/raw/MANIFEST.tsv.

Sources
- ODB CKAN `bizkaibus`: riders per line, month and ticket type (one resource per half-year 2020-2022,
  per quarter 2023-2026). 2026-T1 has no download URL, so it comes from `datastore_search`.
- ODB CKAN `bizkaibus-expediciones-refuerzos`: programmed trips and programmed extra trips per year.
  The "realizadas" files are NOT downloaded: they are the timetable multiplied by days elapsed.
- ODB `informacion-geografica-de-rutas-y-paradas-de-bizkaibus`: its ArcGIS MapServer (the WFS/ZIP
  resources point there) queried as GeoJSON: stops (layer 0) and main routes (layers 2 and 3).
- ODB CKAN `memoria-anual-hacienda-foral-irpf`: table AV111 for 2023 (IRPF by municipio).
- DFB Bizkaibus memorias 2024 and 2025 (PDF, bizkaia.eus), for km driven, official totals and fleet.
"""
from __future__ import annotations

import json
import re
import sys

import requests

from common import CKAN, RAW, check, ckan, fetch, http_get, write_bytes_logged

RIDERS_DS = "bizkaibus"
TRIPS_DS = "bizkaibus-expediciones-refuerzos"
GEO_DS = "informacion-geografica-de-rutas-y-paradas-de-bizkaibus"
IRPF_DS = "memoria-anual-hacienda-foral-irpf"
IRPF_AV111_2023 = "38de6b8d-473a-4494-9857-bbff80d408f6"  # DFBMemoria_IRPF_AV111_20260415.csv = ejercicio 2023
MAPSERVER = "https://geo.bizkaia.eus/arcgisserverinspire/rest/services/Garraioa_Transporte/Bizkaibus/MapServer"
MEMORIAS = {2024: "https://www.bizkaia.eus/documents/d/bizkaibus/05-memoria-2024_c",
            2025: "https://www.bizkaia.eus/documents/d/bizkaibus/05-memoria-2025_c"}
GLOSSARY = "https://gardentasuna.bizkaia.eus/documents/d/gardentasuna/open-data-bizkaia-glosario-bizkaibus"

PERIODS = {"ENERO-JUNIO": (1, 6), "JULIO-DICIEMBRE": (7, 12), "ENERO-MARZO": (1, 3),
           "ABRIL-JUNIO": (4, 6), "JULIO-SEPTIEMBRE": (7, 9), "OCTUBRE-DICIEMBRE": (10, 12)}


def package(name: str, refresh: bool) -> dict:
    path = RAW / "ckan" / f"package_show_{name}.json"
    fetch(path, CKAN + "package_show", dataset_id=name, params={"id": name}, refresh=refresh)
    body = json.loads(path.read_text(encoding="utf-8"))
    check(body.get("success") is True, f"package_show {name} failed")
    return body["result"]


def riders(refresh: bool) -> list[dict]:
    """Return [{path, resource_id, year, m0, m1, source}] for every riders resource."""
    pkg = package(RIDERS_DS, refresh)
    out = []
    for r in pkg["resources"]:
        title = (r.get("title") or {}).get("es", "")
        if not title.startswith("Personas viajeras por tipo de t"):
            continue
        m = re.search(r"(20\d\d)\s*-?\s*([A-Z]+-[A-Z]+)", title)
        check(m is not None and m.group(2) in PERIODS, f"unparsed riders title {title!r}")
        year, (m0, m1) = int(m.group(1)), PERIODS[m.group(2)]
        tag = f"{year}_{m0:02d}-{m1:02d}"
        if r.get("url"):
            path = RAW / "riders" / f"riders_{tag}_{r['id'][:8]}.csv"
            fetch(path, r["url"], RIDERS_DS, r["id"], refresh=refresh)
            source = "csv"
        else:  # 2026-T1: datastore only
            path = RAW / "riders" / f"riders_{tag}_{r['id'][:8]}_datastore.json"
            if refresh or not path.exists():
                url = CKAN + "datastore_search"
                params = {"id": r["id"], "limit": 5000}
                content = http_get(url, params=params)
                res = json.loads(content)["result"]
                check(res["total"] == len(res["records"]), f"datastore {r['id']} truncated")
                write_bytes_logged(path, content, requests.Request("GET", url, params=params).prepare().url,
                                   RIDERS_DS, r["id"])
            source = "datastore"
        out.append({"path": path, "resource_id": r["id"], "year": year, "m0": m0, "m1": m1,
                    "source": source, "title": title})
    return out


def datastore_totals(resource_ids: list[str]) -> dict[str, int]:
    """Row count of each resource in the CKAN datastore (to catch stale CSV snapshots)."""
    return {rid: ckan("datastore_search", id=rid, limit=0)["total"] for rid in resource_ids}


def trips(refresh: bool) -> list[dict]:
    pkg = package(TRIPS_DS, refresh)
    out = []
    for r in pkg["resources"]:
        title = (r.get("title") or {}).get("es", "")
        m = re.search(r"(Expediciones|Refuerzos) (planificad[oa]s|realizad[oa]s)\D*(20\d\d)", title)
        check(m is not None, f"unparsed trips title {title!r}")
        kind, status, year = m.group(1), m.group(2), int(m.group(3))
        if status.startswith("realizad"):
            continue  # cumulative timetable x days elapsed, not trips that ran (red team); never used
        kind = "exp" if kind == "Expediciones" else "ref"
        path = RAW / "trips" / f"{kind}_{year}_{r['id'][:8]}.csv"
        fetch(path, r["url"], TRIPS_DS, r["id"], refresh=refresh)
        out.append({"path": path, "resource_id": r["id"], "year": year, "kind": kind, "title": title})
    return out


def geo(refresh: bool) -> dict:
    pkg = package(GEO_DS, refresh)
    check(any("MapServer" in (r.get("url") or r.get("access_URL") or "") for r in pkg["resources"]),
          "geo dataset no longer points at the Bizkaibus MapServer")
    out = {}
    # stops: 2,378 features, server page size 2,000 -> page with resultOffset
    n = json.loads(http_get(f"{MAPSERVER}/0/query", {"where": "1=1", "returnCountOnly": "true", "f": "json"}))["count"]
    pages = []
    for off in range(0, n, 1000):
        params = {"where": "1=1", "outFields": "*", "outSR": "4326", "orderByFields": "OBJECTID",
                  "resultOffset": off, "resultRecordCount": 1000, "f": "geojson"}
        path = RAW / "geo" / f"stops_{off:05d}.json"
        fetch(path, f"{MAPSERVER}/0/query", GEO_DS, "layer0-paradas", params=params, refresh=refresh)
        pages.append(path)
    out["stops"], out["stops_count"] = pages, n
    for layer, name in [(2, "routes_main_ida"), (3, "routes_main_vuelta")]:
        params = {"where": "1=1", "outFields": "*", "outSR": "4326", "maxAllowableOffset": "0.0003",
                  "geometryPrecision": "5", "f": "geojson"}
        path = RAW / "geo" / f"{name}.json"
        fetch(path, f"{MAPSERVER}/{layer}/query", GEO_DS, f"layer{layer}", params=params, refresh=refresh)
        out[name] = path
    return out


def irpf(refresh: bool) -> dict:
    pkg = package(IRPF_DS, refresh)
    r = next(r for r in pkg["resources"] if r["id"] == IRPF_AV111_2023)
    path = RAW / "irpf" / "AV111_2023.csv"
    fetch(path, r["url"], IRPF_DS, r["id"], refresh=refresh)
    return {"path": path, "resource_id": r["id"], "name": r.get("name")}


def memorias(refresh: bool) -> dict[int, object]:
    out = {}
    for y, url in MEMORIAS.items():
        path = RAW / "memoria" / f"memoria_bizkaibus_{y}.pdf"
        fetch(path, url, f"memoria-bizkaibus-{y}", "", refresh=refresh)
        check(path.read_bytes()[:5] == b"%PDF-", f"memoria {y} is not a PDF")
        out[y] = path
    gpath = RAW / "memoria" / "glosario_bizkaibus.pdf"
    fetch(gpath, GLOSSARY, RIDERS_DS, "glosario", refresh=refresh)
    out["glossary"] = gpath
    return out


def main(refresh: bool = False) -> dict:
    return {"riders": riders(refresh), "trips": trips(refresh), "geo": geo(refresh),
            "irpf": irpf(refresh), "memorias": memorias(refresh)}


if __name__ == "__main__":
    res = main("--refresh" in sys.argv)
    print({k: (len(v) if isinstance(v, list) else "ok") for k, v in res.items()})
