"""Download every raw file the rural pipeline uses, from the source, and record it in MANIFEST.tsv.

Open Data Bizkaia (main data, Base 1.1):
  - explotaciones-ganaderas: registry snapshots (ejercicio 2021..2025) and births (2023..2025)
  - declaracion-superficies: declared surface by crop (ejercicio 2021..2025), for pasture
External complements (clearly marked as such in numbers.json):
  - Gobierno Vasco, Producción y destino de la leche de bovino (miles de litros), 2009..2025
  - Eustat, Censo Agrario 1989/1999/2009, bovinos por tipo (PX_102141_cca_gan01)
  - INE, Censo Agrario 2020, tabla 52057 (explotaciones ganaderas por tipo de ganado y OTE)
"""
from __future__ import annotations

import json

from common import CKAN, RAW, check, fetch, http_get, record

DS_GAN = "explotaciones-ganaderas"
DS_SUP = "declaracion-superficies"

# Pinned resource ids. Registry files are named by extraction date; the ejercicio is one year earlier.
REGISTRY = {  # ejercicio -> (resource_id, expected original file name)
    2021: ("1eda651a-d84b-44c8-9feb-489ca987dde7", "DFBExplotacionesGanaderas_20221128.csv"),
    2022: ("9fd9ee9d-3cbf-4cf8-af19-8211522b3dbc", "DFBExplotacionesGanaderas_20230130.csv"),
    2023: ("5e8ba349-5c96-4f9f-aea5-2c66d7254db4", "DFBExplotacionesGanaderas_20240130.csv"),
    2024: ("eb3e2788-5866-4c10-808f-5307e58566ef", "DFBExplotacionesGanaderas_20250130.csv"),
    2025: ("17485c6f-83c8-4f7d-922c-d0a1272f37c4", "DFBExplotacionesGanaderas_20260130.csv"),
}
# Trap: the 2023 and 2024 births files carry the SAME name (_20250529); only EJERCICIO tells them apart.
BIRTHS = {
    2023: ("3a88be53-a787-4c33-ad70-c2ac11fa7721", "DFBNacimientosGanado_20250529.csv"),
    2024: ("1ee93017-6677-4423-b671-0a1d87ea801f", "DFBNacimientosGanado_20250529.csv"),
    2025: ("55d8841b-a394-4f0b-b43f-cef8626c6d20", "DFBNacimientosGanado_20260215.csv"),
}
SURFACES = {
    2021: ("68bec265-8f0a-4d5e-8474-1f3165b0e127", "DFBDeclaracionSuperficies_20220819.csv"),
    2022: ("c8189df1-d5de-4424-b155-4b902e16112b", "DFBDeclaracionSuperficies_20230201.csv"),
    2023: ("b5cfe68c-3643-453d-8d30-b68c5c13eb08", "DFBDeclaracionSuperficies_20240209.csv"),
    2024: ("ad870e4b-8643-4322-ba40-847eec2a68a6", "DFBDeclaracionSuperficies_20250130.csv"),
    2025: ("9f8e9782-9b77-404d-8c50-47defd93993f", "DFBDeclaracionSuperficies_20260127.csv"),
}

GV_MILK_URL = "https://www.nasdap.net/estadisticas/datos/Bov_producleche_{yy}.csv"
GV_MILK_PAGE = ("https://www.osakidetza.euskadi.eus/estadistica/produccion-y-destino-de-la-leche-de-ganado-bovino-de-la-c-a-de-euskadi/webosk00-sercon/es/")
GV_MILK_YEARS = list(range(2009, 2026))
EUSTAT_CENSO_URL = "https://www.eustat.eus/bankupx/Resources/PX/Databases/DB/PX_102141_cca_gan01.px"
INE_CENSO_URL = "https://www.ine.es/jaxi/files/tpx/es/px/52057.px"


def package(name: str, refresh: bool) -> dict:
    url = f"{CKAN}package_show?id={name}"
    path = RAW / "ckan" / f"package_show_{name}.json"
    if refresh or not path.exists():
        b = http_get(url)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b)
        record(path, name, "", url, b)
    d = json.loads(path.read_bytes())
    check(d.get("success") is True, f"package_show {name} failed")
    return d["result"]


def ckan_files(name: str, pinned: dict, kind: str, refresh: bool) -> dict[int, object]:
    pkg = package(name, refresh)
    res = {r["id"]: r for r in pkg["resources"]}
    out = {}
    for year, (rid, fname) in pinned.items():
        check(rid in res, f"{name}: pinned resource {rid} ({kind} {year}) is gone from the portal")
        r = res[rid]
        check(r.get("name") == fname, f"{name}: resource {rid} renamed {r.get('name')!r}, expected {fname!r}")
        p = fetch(f"{kind}/{kind}_ej{year}_{rid[:8]}.csv", r["url"], name, rid, refresh)
        if r.get("size"):
            check(p.stat().st_size == int(r["size"]),
                  f"{p.name}: {p.stat().st_size} bytes but portal says {r['size']} (truncated download?)")
        out[year] = p
    return out


def run(refresh: bool = False) -> dict:
    paths = {
        "registry": ckan_files(DS_GAN, REGISTRY, "registro", refresh),
        "births": ckan_files(DS_GAN, BIRTHS, "nacimientos", refresh),
        "surfaces": ckan_files(DS_SUP, SURFACES, "superficies", refresh),
        "gv_milk": {},
    }
    for y in GV_MILK_YEARS:
        url = GV_MILK_URL.format(yy=f"{y % 100:02d}")
        paths["gv_milk"][y] = fetch(f"external/gv_leche_bovino_{y}.csv", url, "gobierno-vasco-produccion-leche-bovino", "", refresh)
    paths["eustat_censo"] = fetch("external/eustat_PX_102141_cca_gan01.px", EUSTAT_CENSO_URL, "eustat-censo-agrario", "PX_102141_cca_gan01", refresh)
    paths["ine_censo"] = fetch("external/ine_censo_agrario_2020_t52057.px", INE_CENSO_URL, "ine-censo-agrario-2020", "52057", refresh)
    return paths


if __name__ == "__main__":
    import sys
    for k, v in run(refresh="--refresh" in sys.argv).items():
        print(k, v if not isinstance(v, dict) else len(v))
