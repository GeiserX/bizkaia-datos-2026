"""Line -> municipalities served (from the stops layer) and a simplified GeoJSON of main routes for a map.

Source: ODB `informacion-geografica-de-rutas-y-paradas-de-bizkaibus`, whose WFS/ZIP resources point at the
DFB ArcGIS MapServer `Garraioa_Transporte/Bizkaibus`. Layer 0 = stops (each lists the routes that call
there in `CodificacionRuta`), layers 2/3 = main route outbound/return. The server simplifies the lines
(maxAllowableOffset 0.0003 deg, about 25-30 m) and returns WGS84 (outSR=4326)."""
from __future__ import annotations

import json
import re

import pandas as pd

from common import check

CODE = re.compile(r"(?:^|,)\s*(A\d{4})_")


def stops(paths: list, expected: int) -> pd.DataFrame:
    feats = []
    for p in paths:
        feats += json.loads(p.read_text(encoding="utf-8"))["features"]
    check(len(feats) == expected, f"stops: got {len(feats)} features, server count says {expected}")
    ids = [f["properties"]["OBJECTID"] for f in feats]
    check(len(set(ids)) == len(ids), "stops: duplicated OBJECTID across pages (paging trap)")
    recs = []
    for f in feats:
        p = f["properties"]
        lines = sorted(set(CODE.findall(p.get("CodificacionRuta") or "")))
        lon, lat = f["geometry"]["coordinates"]
        recs.append({"stop": p["CodigoReducidoParada"], "name": p["Denominacion"],
                     "ine": f"{p['CodigoProvincia']}{p['CodigoMunicipio']}", "municipio": p["DescripcionMunicipio"],
                     "provincia": p["DescripcionProvincia"], "lines": lines, "lon": round(lon, 5), "lat": round(lat, 5)})
    df = pd.DataFrame(recs)
    check(df["ine"].str.match(r"^\d{5}$").all(), "stops: municipio code is not 5 digits")
    return df


def line_municipios(st: pd.DataFrame) -> pd.DataFrame:
    x = st.explode("lines").dropna(subset=["lines"]).rename(columns={"lines": "line"})
    out = (x.groupby(["line", "ine", "municipio", "provincia"]).size().rename("n_stops").reset_index()
           .sort_values(["line", "n_stops"], ascending=[True, False]))
    return out


def routes(ida, vuelta) -> list[dict]:
    feats = []
    for p in (ida, vuelta):
        d = json.loads(p.read_text(encoding="utf-8"))
        check(not d.get("exceededTransferLimit"), f"{p.name}: server truncated the route layer")
        feats += d["features"]
    keys = [(f["properties"]["CodigoLinea"], f["properties"]["Sentido"]) for f in feats]
    check(len(set(keys)) == len(keys), "routes: two main routes for one line and direction")
    return feats


def round_coords(g):
    if isinstance(g, list):
        return [round_coords(v) for v in g] if g and isinstance(g[0], list) else [round(v, 5) for v in g]
    return g
