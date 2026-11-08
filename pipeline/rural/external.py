"""External complements (NOT Open Data Bizkaia; Base 1.1 allows them only as complement):
  - Gobierno Vasco: Producción y destino de la leche de bovino por territorio histórico, miles de litros, 2009..2025
  - Eustat: Censo Agrario 1989/1999/2009, bovinos por tipo (vacas lecheras), Bizkaia
  - INE: Censo Agrario 2020, tabla 52057, explotaciones con vacas lecheras y cabezas, Bizkaia
"""
from __future__ import annotations

import csv
import io
import re

from common import Numbers, check, check_manifest, dotted_int, pct, write_csv

SCRIPT = "pipeline/rural/external.py"
GV = ("EXTERNO: Gobierno Vasco, Dpto. de Alimentación, Desarrollo Rural, Agricultura y Pesca, «Producción y destino de "
      "la leche de ganado bovino de la C.A. de Euskadi» (miles de litros), "
      "https://www.osakidetza.euskadi.eus/estadistica/produccion-y-destino-de-la-leche-de-ganado-bovino-de-la-c-a-de-euskadi/webosk00-sercon/es/ "
      "(ficheros https://www.nasdap.net/estadisticas/datos/Bov_producleche_{yy}.csv)")
EUSTAT = ("EXTERNO: Eustat, Censo Agrario, tabla PX_102141_cca_gan01 «Ganadería de la C.A. de Euskadi: bovinos por "
          "comarca, tipo de bovino y unidades» 1989-2009, https://www.eustat.eus/banku/id_102141/indexlistaopera.html")
INE = ("EXTERNO: INE, Censo Agrario 2020, tabla 52057 «Explotaciones ganaderas por tipo de ganado y OTE», "
       "https://www.ine.es/jaxi/files/tpx/es/px/52057.px")


# ---------------------------------------------------------------- Gobierno Vasco milk

def parse_gv_milk(path, year: int) -> dict:
    """Two layouts: 2009-2012 one row per territory (cría, consumo, quesos, nata, venta directa,
    venta central, total); 2013+ one row per concept, one column per territory. Numbers use '.' as
    the thousands separator. Returns Bizkaia {'total': , 'venta_central': } in thousand litres."""
    where = f"GV leche {year} ({path.name})"
    text = path.read_bytes().decode("latin-1")
    check(re.search(r"miles de litros", text, re.I) is not None, f"{where}: unit 'miles de litros' not found")
    check(str(year) in text, f"{where}: the file does not mention {year}")
    rows = [[c.replace("\r", " ").replace("\n", " ").strip() for c in r] for r in csv.reader(io.StringIO(text), delimiter=";")]
    rows = [r for r in rows if any(r)]
    biz_row = [r for r in rows if r and r[0] == "Bizkaia"]
    if biz_row:  # wide layout
        vals = [dotted_int(c, where) or 0 for c in biz_row[0][1:] if c != ""]
        check(len(vals) == 7, f"{where}: wide layout expects 7 values, got {len(vals)}")
        check(sum(vals[:6]) == vals[6], f"{where}: destinations {vals[:6]} do not add up to total {vals[6]}")
        return {"total": vals[6], "venta_central": vals[5], "layout": "wide"}
    head = [r for r in rows if "Bizkaia" in r]
    check(len(head) == 1, f"{where}: cannot find the territory header row (layout changed)")
    col = head[0].index("Bizkaia")

    def val(label: str) -> int:
        hit = [r for r in rows if label.lower() in r[0].lower()]
        check(len(hit) == 1, f"{where}: expected one row '{label}', found {len(hit)}")
        return dotted_int(hit[0][col], where)

    total, cons, com, vd, vc = (val("Total leche"), val("consumida en la explotaci"), val("Leche comercializada"),
                                val("Venta directa"), val("Venta central"))
    check(abs(cons + com - total) <= 2, f"{where}: consumida {cons} + comercializada {com} != total {total}")
    check(abs(vd + vc - com) <= 2, f"{where}: venta directa {vd} + central {vc} != comercializada {com}")
    return {"total": total, "venta_central": vc, "layout": "long"}


# ---------------------------------------------------------------- PC-Axis

def parse_px(path) -> tuple[dict, list[str], list]:
    """Minimal PC-Axis reader: returns (values per variable, variable order, flat data)."""
    raw = path.read_bytes()
    text = raw.decode("iso-8859-15")
    meta, data = text.split("\nDATA=", 1) if "\nDATA=" in text else text.split("DATA=", 1)
    meta = re.sub(r'"\s*\r?\n\s*"', "", meta)  # join continued strings
    meta = re.sub(r'",\s*\r?\n\s*"', '","', meta)

    def strings(s: str) -> list[str]:
        return re.findall(r'"([^"]*)"', s)

    kw = {}
    for m in re.finditer(r'^([A-Z-]+(?:\[[a-z]+\])?)(?:\("([^"]+)"\))?=(.*?);\s*$', meta, re.M | re.S):
        kw[(m.group(1), m.group(2))] = m.group(3)
    stub = strings(kw[("STUB", None)])
    heading = strings(kw[("HEADING", None)])
    order = stub + heading
    values = {v: strings(kw[("VALUES", v)]) for v in order}
    tokens = data.replace(";", " ").split()
    flat = []
    for t in tokens:
        t = t.strip('"')
        flat.append(None if t in ("..", ".", "-", ":", "") else float(t))
    n = 1
    for v in order:
        n *= len(values[v])
    check(len(flat) == n, f"{path.name}: PX data has {len(flat)} cells, dimensions say {n}")
    return values, order, flat


def px_get(values: dict, order: list[str], flat: list, **sel) -> float | None:
    idx = 0
    for v in order:
        check(sel[v] in values[v], f"PX value {sel[v]!r} not in {v}")
        idx = idx * len(values[v]) + values[v].index(sel[v])
    return flat[idx]


# ---------------------------------------------------------------- run

def run(gv_paths: dict, eustat_path, ine_path, N: Numbers) -> dict:
    milk = []
    for y, p in sorted(gv_paths.items()):
        check_manifest(p)
        m = parse_gv_milk(p, y)
        milk.append({"year": y, "bizkaia_total_milk_thousand_l": m["total"],
                     "bizkaia_to_industry_thousand_l": m["venta_central"], "layout": m["layout"]})
    write_csv("external_gv_milk_bizkaia.csv", milk)
    M = {r["year"]: r for r in milk}
    cav_gv = ("Fuente externa (complemento). Miles de litros de leche de vaca producida en Bizkaia; «venta central» = "
              "vendida a la industria láctea. El formato del fichero cambia en 2013.")
    for y in sorted(M):
        yy = f"{y % 100:02d}"
        N.add(f"rural.ext.gv_milk_total_thousand_l.{y}", M[y]["bizkaia_total_milk_thousand_l"], "miles de litros",
              f"Leche de vaca producida en Bizkaia en {y}", "Fila «Total leche», columna Bizkaia.", [GV.format(yy=yy)], SCRIPT, cav_gv)
        N.add(f"rural.ext.gv_milk_to_industry_thousand_l.{y}", M[y]["bizkaia_to_industry_thousand_l"], "miles de litros",
              f"Leche de vaca de Bizkaia vendida a la industria en {y}", "Fila «Venta central», columna Bizkaia.",
              [GV.format(yy=yy)], SCRIPT, cav_gv)
    for a, b in ((2021, 2025), (2009, 2025)):
        N.add(f"rural.ext.gv_milk_total.change_{a}_{b}_pct",
              pct(M[a]["bizkaia_total_milk_thousand_l"], M[b]["bizkaia_total_milk_thousand_l"]), "%",
              f"Variación de la leche de vaca producida en Bizkaia {a}-{b}", f"({b} − {a}) / {a}, fila «Total leche».",
              [GV.format(yy=f"{a % 100:02d}"), GV.format(yy=f"{b % 100:02d}")], SCRIPT, cav_gv)

    # Eustat census 1989/1999/2009
    check_manifest(eustat_path)
    ev, eo, ef = parse_px(eustat_path)
    check(eo == ["comarca", "ganadería: bovinos", "unidades", "periodo"], f"Eustat PX dimensions changed: {eo}")
    cens = []
    for y in ("1989", "1999", "2009"):
        cens.append({"year": int(y), "source": "Eustat Censo Agrario",
                     "bizkaia_holdings_with_dairy_cows": int(px_get(ev, eo, ef, comarca="Bizkaia", **{"ganadería: bovinos": "--Vacas. Lecheras", "unidades": "N explotaciones", "periodo": y})),
                     "bizkaia_dairy_cows": int(px_get(ev, eo, ef, comarca="Bizkaia", **{"ganadería: bovinos": "--Vacas. Lecheras", "unidades": "N cabezas", "periodo": y}))})
    # INE census 2020
    check_manifest(ine_path)
    iv, io_, if_ = parse_px(ine_path)
    check(io_ == ["Ámbito territorial", "OTE", "Tipos de ganado", "Características básicas de la explotación", "Tipo de dato"],
          f"INE PX dimensions changed: {io_}")
    sel = {"Ámbito territorial": "48 Bizkaia", "OTE": "Total OTE", "Tipos de ganado": "1.1.1 Vacas Lecheras", "Tipo de dato": "Valor"}
    cens.append({"year": 2020, "source": "INE Censo Agrario 2020",
                 "bizkaia_holdings_with_dairy_cows": int(px_get(iv, io_, if_, **sel, **{"Características básicas de la explotación": "Explotaciones"})),
                 "bizkaia_dairy_cows": int(px_get(iv, io_, if_, **sel, **{"Características básicas de la explotación": "Cabezas"}))})
    write_csv("external_censo_agrario_bizkaia.csv", cens)
    cav_c = ("Fuente externa (complemento). Censo Agrario: explotaciones con al menos una vaca lechera y número de vacas "
             "lecheras. 1989-2009 en la explotación de Eustat; 2020 en la del INE (umbrales y método pueden diferir). No "
             "es comparable uno a uno con los registros del registro ganadero foral.")
    for r in cens:
        src = INE if r["year"] == 2020 else EUSTAT
        N.add(f"rural.ext.censo_dairy_holdings.{r['year']}", r["bizkaia_holdings_with_dairy_cows"], "explotaciones",
              f"Explotaciones con vacas lecheras en Bizkaia, Censo Agrario {r['year']}", "Explotaciones con vacas lecheras.",
              [src], SCRIPT, cav_c)
        N.add(f"rural.ext.censo_dairy_cows.{r['year']}", r["bizkaia_dairy_cows"], "vacas",
              f"Vacas lecheras en Bizkaia, Censo Agrario {r['year']}", "Cabezas de vacas lecheras.", [src], SCRIPT, cav_c)
    C = {r["year"]: r for r in cens}
    N.add("rural.ext.censo_dairy_holdings.change_2009_2020_pct",
          pct(C[2009]["bizkaia_holdings_with_dairy_cows"], C[2020]["bizkaia_holdings_with_dairy_cows"]), "%",
          "Variación de explotaciones con vacas lecheras en Bizkaia, 2009-2020", "(2020 − 2009) / 2009.", [EUSTAT, INE], SCRIPT, cav_c)
    return {"milk": milk, "censo": cens}
