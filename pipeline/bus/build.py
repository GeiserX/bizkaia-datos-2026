"""Turn the raw inputs into chart tables (data/derived/bus/) and the numbers registry (numbers.json)."""
from __future__ import annotations

import json

import pandas as pd

import geo
import irpf
import memoria
import riders
import supply
from common import (DERIVED, DS_FARES, DS_GEO, DS_IRPF, DS_MEM24, DS_MEM25, DS_RIDERS, DS_TRIPS, Numbers, check, pct)

S = "build.py"
FULL_YEARS = range(2021, 2026)  # riders and programmed trips both exist for whole years 2021-2025
URIBE = "Uribe-Kosta y Margen Izquierda-UPV"
EVENTS = [
    {"date": "2024-01-01", "label_es": "Los títulos Bidai 50, Bidai 70 y Bidai Oro empiezan a valer en Bizkaibus",
     "kind": "point", "data_check": "first month with B50/B70/BORO riders > 0 in the ODB riders files",
     "sources": ["https://www.deia.eus/bizkaia/2023/12/29/bizkaibus-incorpora-1-enero-titulos-7692690.html"]},
    # The 50 % discount on Bizkaibus Barik titles (Creditrans, Gizatrans) began on 2022-09-01 (DFB Consejo de
    # Gobierno, 24 Aug 2022) and was renewed without a break: 1 Jan-30 Jun 2023 (DFB anuncio, acuerdo of
    # 27 Dec 2022), to the end of 2023 (COPE 27 Jun 2023), to 13 Jan 2024 (Deia 29 Dec 2023), 14 Jan 2024 to
    # 13 Jan 2025 (DFB news 11 Jan 2024), then to 30 Jun 2025 (Deia 19 Feb 2025). From 2025-07-01 it is 40 %
    # on Creditrans and Gizatrans, extended to 2026-12-31 (Bizkaibus notice, 16 Apr 2026). So the 2022
    # baseline already has four discounted months and the discount cannot explain the 2024 jump.
    {"date": "2022-09-01", "end": "2025-06-30", "kind": "range",
     "label_es": "Descuento del 50 % en los títulos Barik (Creditrans y Gizatrans)",
     "sources": ["https://www.bizkaia.eus/es/web/bizkaibus/-/reducci%C3%93n-de-tarifas-bizkaibus-del-50-entre-el-1-de-septiembre-y-el-31-de-diciembre-de-2022",
                 "https://www.bizkaia.eus/documents/2455483/10078944/07+Anuncio+Bizkaibus+descuentos+50+tarifas.pdf",
                 "https://www.cope.es/actualidad/espana/noticias/bizkaibus-bilbobus-mantendran-descuento-del-ininterrumpidamente-hasta-fin-ano-20230627_2785732",
                 "https://www.deia.eus/bizkaia/2023/12/29/bizkaibus-incorpora-1-enero-titulos-7692690.html",
                 "https://www.bizkaia.eus/eu/web/comunicacion/berriak/-/news/detailView/la-diputacion-aprueba-el-descuento-del-50-en-bizkaibus-en-los-titulos-propios-creditrans-y-gizatrans",
                 "https://orain.eus/es/actualidad/economia/2024/01/11/bizkaibus-aplicara-descuento-del-50-desde-dia-14-y-durante-ano/",
                 "https://www.deia.eus/bizkaia/2025/02/19/ctb-mantendra-descuento-40-1-9299280.html"]},
    {"date": "2025-07-01", "end": "2026-12-31", "kind": "range",
     "label_es": "Descuento del 40 % en los títulos Barik",
     "sources": ["https://www.deia.eus/bizkaia/2025/02/19/ctb-mantendra-descuento-40-1-9299280.html",
                 "https://orain.eus/es/actualidad/economia/2026/02/05/bizkaia-mantiene-hasta-el-31-de-diciembre-los-descuentos-al-transporte-publico/",
                 "https://www.bizkaia.eus/es/web/bizkaibus/-/gratuidad-hasta-14-a%C3%B1os-y-descuentos-en-bizkaibus-hasta-el-31-de-diciembre-de-2026"]},
]


def write_csv(df: pd.DataFrame, name: str) -> None:
    df.to_csv(DERIVED / name, index=False)


def build(inp: dict, ds_totals: dict[str, int]) -> Numbers:
    DERIVED.mkdir(parents=True, exist_ok=True)
    N = Numbers()

    # ------------------------------------------------------------ riders
    R = riders.load(inp["riders"], ds_totals)
    last_year = int(R.year.max())
    last_month = int(R[R.year == last_year].month.max())
    check(last_month == 6, f"expected the last published month to be June, got {last_month}: update the H1 numbers")
    tick_cols = [c for c in riders.TICKETS if c in R]
    write_csv(R[["year", "month", "line", "name", "riders"]].sort_values(["year", "month", "line"]),
              "riders_line_month.csv")
    fam = (R.melt(id_vars=["year", "month"], value_vars=tick_cols, var_name="ticket", value_name="n")
           .rename(columns={"n": "riders"}).assign(family=lambda d: d.ticket.map(riders.TICKETS)))
    tm = fam.groupby(["year", "month", "family"]).riders.sum().reset_index()
    write_csv(tm, "tickets_month.csv")
    ty = fam.groupby(["year", "family"]).riders.sum().reset_index()
    ty["share_pct"] = (100 * ty.riders / ty.groupby("year").riders.transform("sum")).round(2)
    ty["months"] = ty.year.map(R.groupby("year").month.nunique())
    write_csv(ty, "tickets_year.csv")
    write_csv(fam.groupby(["year", "ticket", "family"]).riders.sum().reset_index(), "tickets_year_detail.csv")

    mon = R.groupby(["year", "month"]).riders.sum().reset_index()
    wide = tm.pivot_table(index=["year", "month"], columns="family", values="riders").reset_index()
    mon = mon.merge(wide, on=["year", "month"])
    mon.insert(2, "date", pd.to_datetime(dict(year=mon.year, month=mon.month, day=1)).dt.strftime("%Y-%m"))
    mon["bidai_launch"] = mon.date == "2024-01"
    mon["barik_50pct_discount"] = mon.date.between("2022-09", "2025-06")
    write_csv(mon, "riders_month.csv")
    for ev in EVENTS:
        if ev["kind"] == "range":
            pc = int(ev["label_es"].split(" %")[0].split()[-1])
            N.add(f"barik_discount_pct_{ev['date'][:7].replace('-', '_')}", pc, "%",
                  f"Descuento en los títulos Barik de Bizkaibus (Creditrans y Gizatrans) del {ev['date']} al {ev['end']}",
                  "Rebaja sobre la tarifa de los títulos que se pagan con la tarjeta Barik, según los acuerdos de la Diputación y la prensa citada.",
                  [DS_FARES], S, "No es un dato de ODB: fechas y porcentaje vienen de las fuentes de events.json. "
                  "El periodo une varias prórrogas sin interrupción.")
    (DERIVED / "events.json").write_text(json.dumps(EVENTS, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    ry = R.groupby("year").riders.sum()
    for y in range(2020, 2026):
        N.add(f"riders_{y}", int(ry[y]), "viajes", f"Viajes en Bizkaibus en {y} (5 concesiones)",
              "Suma de todas las columnas de título de los ficheros de viajeros de ODB, todas las líneas, 12 meses.",
              [DS_RIDERS], S, "Cubre 5 de las 6 concesiones: falta Uribe-Kosta y Margen Izquierda-UPV. "
              "Un viaje es un registro de los ficheros por tipo de título (incluye billetes sencillos y menores de 6 años), "
              "no una persona distinta.")
    h1 = R[R.month <= 6].groupby("year").riders.sum()
    N.add("riders_h1_2025", int(h1[2025]), "viajes", "Viajes de enero a junio de 2025", "Suma ene-jun 2025, 5 concesiones.", [DS_RIDERS], S)
    N.add("riders_h1_2026", int(h1[2026]), "viajes", "Viajes de enero a junio de 2026", "Suma ene-jun 2026, 5 concesiones.", [DS_RIDERS], S,
          "Último semestre publicado (2026-T2). Los ficheros de 2026 ya no traen columna TOTAL: se suma cada título.")
    N.add("riders_h1_growth_2026_vs_2025_pct", pct(h1[2026], h1[2025]), "%", "Crecimiento de viajes ene-jun 2026 frente a ene-jun 2025",
          "100 x (H1 2026 / H1 2025 - 1).", [DS_RIDERS], S)
    N.add("riders_growth_2022_2025_pct", pct(ry[2025], ry[2022]), "%", "Crecimiento de viajes 2022-2025",
          "100 x (viajes 2025 / viajes 2022 - 1), 5 concesiones.", [DS_RIDERS], S,
          "2022 aún arrastra la pandemia; citar junto a la comparación con ene-feb 2020. El descuento del 50 % en Barik ya regía desde septiembre de 2022; lo nuevo de 2024 son los títulos Bidai.")
    for a, b in [(2022, 2023), (2023, 2024), (2024, 2025)]:
        N.add(f"riders_growth_{a}_{b}_pct", pct(ry[b], ry[a]), "%", f"Crecimiento de viajes {a}-{b}",
              f"100 x (viajes {b} / viajes {a} - 1), 5 concesiones.", [DS_RIDERS], S)
    jf = {y: int(R[(R.year == y) & (R.month <= 2)].riders.sum()) for y in (2020, 2025, 2026)}
    N.add("riders_janfeb_2020", jf[2020], "viajes", "Viajes en enero y febrero de 2020 (antes de la pandemia)",
          "Suma ene+feb 2020.", [DS_RIDERS], S, "No hay datos de 2019 en ODB: es la única base prepandemia.")
    N.add("riders_janfeb_2026", jf[2026], "viajes", "Viajes en enero y febrero de 2026", "Suma ene+feb 2026.", [DS_RIDERS], S)
    N.add("riders_janfeb_2026_vs_2020_pct", pct(jf[2026], jf[2020]), "%", "Viajes ene-feb 2026 frente a ene-feb 2020",
          "100 x (ene+feb 2026 / ene+feb 2020 - 1).", [DS_RIDERS], S)
    mt = R.groupby(["year", "month"]).riders.sum()
    (my, mm), mv = mt.idxmax(), int(mt.max())
    lastm = R[["year", "month"]].drop_duplicates().sort_values(["year", "month"]).iloc[-1]
    N.add("riders_last_month", f"{int(lastm.year)}-{int(lastm.month):02d}", "mes", "Último mes publicado de viajes",
          "Mes más reciente de los ficheros de viajeros de ODB.", [DS_RIDERS], S)
    N.add("riders_resources", int(len(inp["riders"])), "recursos", "Recursos de viajeros usados",
          "Recursos «Personas viajeras por tipo de título» del conjunto Bizkaibus (semestrales 2020-2022, trimestrales desde 2023).",
          [DS_RIDERS], S)
    N.add("record_month_riders", mv, "viajes", f"Mes con más viajes: {my}-{mm:02d}", "Máximo mensual de la serie 2020-01 a 2026-06.",
          [DS_RIDERS], S, "Récord dentro de las 5 concesiones de ODB, no de todo Bizkaibus.")
    N.add("record_month", f"{my}-{mm:02d}", "mes", "Mes récord de viajes", "Mes del máximo mensual.", [DS_RIDERS], S)
    (ly, lm_), lv = mt.idxmin(), int(mt.min())
    N.add("lowest_month_riders", lv, "viajes", f"Mes con menos viajes: {ly}-{lm_:02d}", "Mínimo mensual de la serie (confinamiento).",
          [DS_RIDERS], S)
    N.add("lowest_month", f"{ly}-{lm_:02d}", "mes", "Mes con menos viajes", "Mes del mínimo mensual.", [DS_RIDERS], S)
    lines25 = R[R.year == 2025].groupby("line").riders.sum()
    N.add("lines_in_riders_files_2025", int(len(lines25)), "líneas", "Líneas en los ficheros de viajeros de 2025",
          "Códigos de línea distintos en 2025.", [DS_RIDERS], S, "Incluye A3521, que figura con 0 viajes de 2021 a 2025.")
    N.add("lines_with_riders_2025", int((lines25 > 0).sum()), "líneas", "Líneas con viajeros en 2025",
          "Líneas con más de 0 viajes en 2025 en ODB.", [DS_RIDERS], S)
    dead = R[R.year.between(2021, 2025)].groupby("line").riders.sum()
    check(list(dead[dead == 0].index) == ["A3521"], f"lines with 0 riders 2021-2025 changed: {list(dead[dead == 0].index)}")

    # tickets
    first_bidai = R[R[[c for c in riders.BIDAI if c in R]].sum(axis=1) > 0][["year", "month"]].min()
    fb = f"{int(first_bidai.year)}-{int(first_bidai.month):02d}"
    check(fb == "2024-01", f"first Bidai month is {fb}, the launch was 2024-01")
    N.add("bidai_first_month", fb, "mes", "Primer mes con viajes Bidai 50 / 70 / Oro", "Primer mes con B50, B70 o BORO > 0.",
          [DS_RIDERS], S)
    tyw = ty.pivot_table(index="year", columns="family", values="riders")
    for y in (2024, 2025):
        N.add(f"bidai_riders_{y}", int(tyw.loc[y, "Bidai 50 / 70 / Oro"]), "viajes", f"Viajes con Bidai 50 / 70 / Oro en {y}",
              "Suma de B50, B70, BORO y sus variantes de familia numerosa (F20, F50).", [DS_RIDERS], S)
    for y in (2023, 2025):
        sh = ty[(ty.year == y)].set_index("family").share_pct
        N.add(f"creditrans_share_{y}_pct", float(sh["Creditrans"]), "%", f"Peso del monedero Creditrans (Barik) en {y}",
              "Viajes Creditrans (+F20, F50) / todos los viajes del año.", [DS_RIDERS], S)
        if y == 2025:
            N.add("bidai_share_2025_pct", float(sh["Bidai 50 / 70 / Oro"]), "%", "Peso de Bidai 50 / 70 / Oro en 2025",
                  "Viajes Bidai / todos los viajes de 2025.", [DS_RIDERS], S)

    # ------------------------------------------------------------ programmed trips
    Sx, days = supply.load(inp["trips"])
    T = supply.per_line_year(Sx)
    rl = R.groupby(["year", "line"]).riders.sum().rename("riders").reset_index()
    T = T.merge(rl, on=["year", "line"], how="left")
    T["has_riders"] = T.riders.fillna(0) > 0
    write_csv(T.drop(columns=["riders"]), "trips_line_year.csv")
    tt = T.groupby("year").trips_total.sum()
    for y in range(2021, 2027):
        N.add(f"trips_programmed_{y}", int(tt[y]), "expediciones", f"Expediciones programadas en {y} (con refuerzos)",
              "Suma de días x (idas + vueltas al día) de los ficheros Expediciones y Refuerzos planificados del año, todas las líneas (6 concesiones).",
              [DS_TRIPS], S, ("Horario publicado en septiembre de 2021" if y == 2021 else "Horario publicado en enero")
              + ": no recoge cambios hechos durante el año. Para el servicio realizado, usar los km de la memoria.")
    N.add("trips_growth_2022_2025_pct", pct(tt[2025], tt[2022]), "%", "Crecimiento de las expediciones programadas 2022-2025",
          "100 x (expediciones 2025 / 2022 - 1), todas las líneas.", [DS_TRIPS], S)
    N.add("trips_growth_2025_2026_pct", pct(tt[2026], tt[2025]), "%", "Crecimiento de las expediciones programadas 2025-2026",
          "100 x (expediciones 2026 / 2025 - 1), todas las líneas.", [DS_TRIPS], S)
    full_year = days.groupby("year").full_year.sum()
    N.add("lines_full_year_timetable_2025", int(full_year[2025]), "líneas", "Líneas con horario todos los días del año (2025)",
          "Líneas cuyos días de temporada x tipo de día suman 365.", [DS_TRIPS], S)

    # matched lines: in both files, riders > 0
    sysrows = []
    M = memoria.load(inp["memorias"])
    ML = M["lines"]
    uribe = set(ML[(ML.concession == URIBE) & (ML.line != "OTROS")].line)
    for y in FULL_YEARS:
        ty_ = T[T.year == y]
        unmatched = ty_[~ty_.has_riders]
        # the same 11 lines every year 2021-2025
        check(set(unmatched.line) == uribe, f"{y}: trips lines without ODB riders {sorted(unmatched.line)} are not "
              f"exactly the {URIBE} concession {sorted(uribe)}")
        m = ty_[ty_.has_riders]
        check(m.riders.sum() == ry[y], f"{y}: riders on matched lines {m.riders.sum()} != all ODB riders {ry[y]} "
              "(a line with riders has no programmed trips)")
        rpt = round(m.riders.sum() / m.trips_total.sum(), 2)
        sysrows.append({"year": y, "riders_odb": int(ry[y]), "trips_all_lines": int(ty_.trips_total.sum()),
                        "trips_matched_lines": int(m.trips_total.sum()), "lines_matched": int(len(m)),
                        "lines_without_odb_riders": int(len(unmatched)), "riders_per_trip_matched": rpt})
        N.add(f"trips_matched_{y}", int(m.trips_total.sum()), "expediciones", f"Expediciones programadas {y} en líneas con viajeros en ODB",
              "Expediciones + refuerzos programados de las líneas que tienen viajeros en ODB ese año.", [DS_TRIPS, DS_RIDERS], S)
        N.add(f"riders_per_trip_matched_{y}", rpt, "viajes por expedición", f"Viajes por expedición programada en {y}",
              "Viajes ODB / expediciones programadas de las mismas líneas (sin la concesión Uribe-Kosta, que no publica viajeros).",
              [DS_RIDERS, DS_TRIPS], S, "No es ocupación: no hay capacidad, hora punta ni datos por parada. "
              "El denominador es programado, no realizado.")
    N.add("lines_without_odb_riders_2025", sysrows[-1]["lines_without_odb_riders"], "líneas",
          "Líneas con expediciones pero sin viajeros en ODB (2025)", "Líneas del fichero de expediciones ausentes de los ficheros de viajeros.",
          [DS_TRIPS, DS_RIDERS, DS_MEM25], S, "Son exactamente las 11 líneas de la concesión Uribe-Kosta y Margen Izquierda-UPV.")
    N.add("trips_lines_without_odb_riders_2025", sysrows[-1]["trips_all_lines"] - sysrows[-1]["trips_matched_lines"], "expediciones",
          "Expediciones programadas 2025 de las líneas sin viajeros en ODB", "Expediciones de las líneas excluidas del cociente.",
          [DS_TRIPS], S)
    tm_ = {r["year"]: r["trips_matched_lines"] for r in sysrows}
    N.add("trips_matched_growth_2022_2025_pct", pct(tm_[2025], tm_[2022]), "%",
          "Crecimiento de expediciones programadas 2022-2025 en líneas con viajeros", "Mismo perímetro que los viajes de ODB.",
          [DS_TRIPS, DS_RIDERS], S)

    # ------------------------------------------------------------ memoria: official totals, km, fleet
    comp = M["comparativa"]
    off = {}
    for y, src in [(2023, 2024), (2024, 2025), (2025, 2025)]:
        c = comp[src]
        off[("riders", y)] = c[(c.block == "riders") & (c.concession == "TOTAL")][y].iloc[0]
        off[("km", y)] = c[(c.block == "km") & (c.concession == "TOTAL")][y].iloc[0]
        off[("uribe", y)] = c[(c.block == "riders") & (c.concession == URIBE)][y].iloc[0]
    for y in (2023, 2024, 2025):
        ds = [DS_MEM24] if y == 2023 else [DS_MEM25]
        N.add(f"official_riders_{y}", int(off[("riders", y)]), "viajeros", f"Viajeros de Bizkaibus en {y}, total oficial (6 concesiones)",
              "Tabla 'Comparativa viajes y kilómetros' de la Memoria Servicio Bizkaibus.", ds, S)
        N.add(f"official_km_{y}", round(float(off[("km", y)]), 2), "km", f"Kilómetros recorridos por Bizkaibus en {y}",
              "Tabla 'Comparativa viajes y kilómetros' de la Memoria Servicio Bizkaibus (km recorridos).", ds, S,
              "Es la mejor medida de servicio realizado que tenemos; solo 2023-2025.")
        cov = round(100 * ry[y] / off[("riders", y)], 2)
        N.add(f"coverage_odb_vs_official_{y}_pct", cov, "%", f"Parte de los viajeros oficiales de {y} que publica ODB",
              "Viajes ODB / total oficial de la memoria.", [DS_RIDERS] + ds, S, "ODB no publica la concesión Uribe-Kosta y Margen Izquierda-UPV.")
        gap = ry[y] - (off[("riders", y)] - off[("uribe", y)])
        check(abs(gap) / off[("riders", y)] < 0.001, f"{y}: ODB riders {ry[y]} vs memoria total minus Uribe "
              f"{off[('riders', y)] - off[('uribe', y)]} differ by {gap} (>0.1%): number-format trap or a missing file")
        sysrows[[r["year"] for r in sysrows].index(y)].update(
            {"official_riders": int(off[("riders", y)]), "official_km": round(float(off[("km", y)]), 2),
             "official_riders_uribe": int(off[("uribe", y)]), "coverage_pct": cov, "odb_minus_official_without_uribe": int(gap)})
    write_csv(pd.DataFrame(sysrows), "system_year.csv")
    gaps = {r["year"]: (abs(r["odb_minus_official_without_uribe"]), r["official_riders"]) for r in sysrows if "official_riders" in r}
    N.add("max_abs_gap_odb_vs_official_2023_2025", int(max(g for g, _ in gaps.values())), "viajes",
          "Mayor diferencia anual entre ODB y la memoria sin la concesión que falta (2023-2025)",
          "Máximo de |viajes ODB - (total oficial - Uribe-Kosta y Margen Izquierda-UPV)| en 2023, 2024 y 2025.",
          [DS_RIDERS, DS_MEM24, DS_MEM25], S)
    N.add("max_gap_odb_vs_official_2023_2025_pct", round(max(100 * g / o for g, o in gaps.values()), 3), "%",
          "Mayor diferencia anual entre ODB y la memoria, en % del total oficial (2023-2025)",
          "Máximo de |viajes ODB - (total oficial - Uribe)| / total oficial, en %.", [DS_RIDERS, DS_MEM24, DS_MEM25], S)
    N.add("official_riders_uribe_2025", int(off[("uribe", 2025)]), "viajeros", "Viajeros 2025 de la concesión Uribe-Kosta y Margen Izquierda-UPV",
          "Tabla comparativa de la memoria 2025.", [DS_MEM25], S, "Esta concesión no está en los ficheros de viajeros de ODB.")
    N.add("official_riders_growth_2024_2025_pct", pct(off[("riders", 2025)], off[("riders", 2024)]), "%",
          "Crecimiento oficial de viajeros 2024-2025 (6 concesiones)", "Memoria 2025.", [DS_MEM25], S)
    N.add("official_riders_growth_2023_2025_pct", pct(off[("riders", 2025)], off[("riders", 2023)]), "%",
          "Crecimiento oficial de viajeros 2023-2025 (6 concesiones)", "100 x (viajeros 2025 / viajeros 2023 - 1), memorias 2024 y 2025.",
          [DS_MEM24, DS_MEM25], S, "Mismo perímetro y periodo que los km recorridos 2023-2025.")
    for a, b in [(2023, 2024), (2024, 2025), (2023, 2025)]:
        N.add(f"official_km_growth_{a}_{b}_pct", pct(off[("km", b)], off[("km", a)]), "%", f"Crecimiento de los km recorridos {a}-{b}",
              "100 x (km b / km a - 1), memorias 2024 y 2025.", [DS_MEM24, DS_MEM25], S)
    N.add("concessions_total", 6, "concesiones", "Concesiones de Bizkaibus", "Concesiones listadas en la memoria 2025.", [DS_MEM25], S)
    N.add("concessions_in_odb_riders", 5, "concesiones", "Concesiones con viajeros publicados en ODB",
          "Todas menos Uribe-Kosta y Margen Izquierda-UPV (comprobado línea a línea).", [DS_RIDERS, DS_MEM25], S)
    # per-line agreement with the memoria
    for y in (2024, 2025):
        o = R[R.year == y].groupby("line").riders.sum()
        o = o[o > 0]
        mm_ = ML[(ML.year == y) & (ML.line != "OTROS")].set_index("line").riders
        check(set(o.index) <= set(mm_.index), f"{y}: ODB lines missing from the memoria {set(o.index) - set(mm_.index)}")
        d = (o - mm_.reindex(o.index)).abs()
        if y == 2025:
            check(d.max() == 0, f"2025 ODB riders per line differ from the memoria 2025 (max {d.max()} on {d.idxmax()})")
        N.add(f"memoria_vs_odb_max_abs_diff_{y}", int(d.max()), "viajes", f"Mayor diferencia por línea entre ODB y la memoria {y}",
              "Máximo |viajes ODB - viajes memoria| por línea.", [DS_RIDERS, DS_MEM24 if y == 2024 else DS_MEM25], S,
              "2025 coincide en todas las líneas. En 2024 la mayor diferencia es la línea " + str(d.idxmax()) if y == 2024 else "")
    fl = M["fleet"]
    for key, d in [("fleet_2024_01_01", "01/01/2024"), ("fleet_2024_12_31", "31/12/2024"), ("fleet_2025_12_31", "31/12/2025")]:
        check(d in fl, f"fleet figure for {d} not found in the memorias")
        N.add(key, fl[d], "autobuses", f"Autobuses de la flota Bizkaibus a {d}", "Memoria Servicio Bizkaibus, apartado Flota.",
              [DS_MEM24 if "2024" in d else DS_MEM25], S, "Toda la flota (6 concesiones).")
    check((fl["01/01/2024"], fl["31/12/2025"]) == (338, 369), f"fleet changed: {fl}")
    N.add("fleet_growth_2024_2025_pct", pct(fl["31/12/2025"], fl["01/01/2024"]), "%", "Crecimiento de la flota 1 ene 2024 - 31 dic 2025",
          "100 x (369 / 338 - 1).", [DS_MEM24, DS_MEM25], S)
    write_csv(pd.DataFrame([{"date": d, "buses": n} for d, n in fl.items()]), "fleet.csv")

    # ------------------------------------------------------------ geography
    g = inp["geo"]
    st = geo.stops(g["stops"], g["stops_count"])
    lm = geo.line_municipios(st)
    write_csv(lm, "line_municipios.csv")
    routes = geo.routes(g["routes_main_ida"], g["routes_main_vuelta"])
    route_lines = {f["properties"]["CodigoLinea"] for f in routes}
    check(route_lines == set(T[T.year == 2026].line), f"route layer lines != 2026 timetable lines: {route_lines ^ set(T[T.year == 2026].line)}")
    check(set(lm.line) == route_lines, f"stop layer lines != route layer lines: {set(lm.line) ^ route_lines}")

    # ------------------------------------------------------------ per line master table
    names = R.sort_values(["year", "month"]).drop_duplicates("line", keep="last").set_index("line").name
    tnames = T.sort_values("year").drop_duplicates("line", keep="last").set_index("line").name
    conc = ML.sort_values("year").drop_duplicates("line", keep="last").set_index("line").concession
    lines = sorted(set(T.line) | set(R.line))
    tab = pd.DataFrame({"line": lines})
    tab["group"] = tab.line.str[:3]
    tab["name"] = tab.line.map(names).fillna(tab.line.map(tnames))
    tab["concession"] = tab.line.map(conc)
    tab["in_odb_riders"] = tab.line.isin(set(R[R.riders > 0].line))
    ryl = R.groupby(["line", "year"]).riders.sum().unstack()
    for y in range(2020, 2026):
        tab[f"riders_{y}"] = tab.line.map(ryl[y])
    rh = R[R.month <= 6].groupby(["line", "year"]).riders.sum().unstack()
    tab["riders_h1_2025"], tab["riders_h1_2026"] = tab.line.map(rh[2025]), tab.line.map(rh[2026])
    tyl = T.pivot_table(index="line", columns="year", values="trips_total")
    for y in range(2021, 2027):
        tab[f"trips_{y}"] = tab.line.map(tyl[y])
    for y in FULL_YEARS:  # riders per trip only where the line has ODB riders
        ok = tab[f"riders_{y}"].fillna(0) > 0
        tab[f"riders_per_trip_{y}"] = (tab[f"riders_{y}"] / tab[f"trips_{y}"]).where(ok).round(2)
    for y in (2024, 2025):
        k = ML[(ML.year == y) & (ML.line != "OTROS")].set_index("line")
        tab[f"km_{y}"] = tab.line.map(k.km)
        tab[f"memoria_riders_{y}"] = tab.line.map(k.riders)
    tab["riders_growth_2022_2025_pct"] = (100 * (tab.riders_2025 / tab.riders_2022 - 1)).round(2)
    tab["trips_growth_2022_2025_pct"] = (100 * (tab.trips_2025 / tab.trips_2022 - 1)).round(2)
    tab["km_growth_2024_2025_pct"] = (100 * (tab.km_2025 / tab.km_2024 - 1)).round(2)
    mun = lm[lm.provincia == "BIZKAIA"].groupby("line").municipio.apply(lambda s: "; ".join(sorted(s)))
    tab["municipios"] = tab.line.map(mun)
    tab["n_municipios"] = tab.line.map(lm.groupby("line").ine.nunique())
    # where each line stands among the others (for the line card); ODB lines only
    okr = tab.in_odb_riders & tab.riders_per_trip_2025.notna()
    tab["rank_rpt_2025"] = tab.riders_per_trip_2025.where(okr).rank(ascending=False, method="min").astype("Int64")
    tab["rank_rpt_2025_of"] = int(okr.sum())
    okg = tab.in_odb_riders & tab.riders_growth_2022_2025_pct.notna() & tab.trips_growth_2022_2025_pct.notna()
    g = tab.riders_growth_2022_2025_pct.where(okg)
    tab["riders_growth_beats_pct"] = g.apply(lambda v: None if pd.isna(v) else round(100 * float((g < v).sum()) / int(okg.sum()))).astype("Int64")
    write_csv(tab, "lines.csv")
    N.add("lines_compared_2022_2025", int(okg.sum()), "líneas", "Líneas con viajes y expediciones en 2022 y 2025",
          "Líneas con viajeros en ODB y crecimiento de viajes y de expediciones programadas 2022-2025 definidos.", [DS_RIDERS, DS_TRIPS], S)
    tg = tab.trips_growth_2022_2025_pct.where(okg).dropna()
    N.add("lines_trips_change_within_1pct", int((tg.abs() < 1).sum()), "líneas",
          "Líneas cuyas expediciones programadas cambiaron menos de un 1 % (2022-2025)", "|crecimiento de expediciones 2022-2025| < 1 %, mismas líneas.",
          [DS_TRIPS], S, "Un cambio de pocas décimas suele venir del calendario (un día laborable más o menos).")
    N.add("lines_ranked_rpt_2025", int(okr.sum()), "líneas", "Líneas con viajes por expedición en 2025",
          "Líneas con viajeros en ODB y expediciones programadas en 2025.", [DS_RIDERS, DS_TRIPS], S)
    check(tab[tab.in_odb_riders].concession.ne(URIBE).all(), "a line with ODB riders belongs to the Uribe concession")

    # groups (line-code prefix, e.g. A31), matched lines only
    gr = []
    for y in FULL_YEARS:
        m = tab[tab[f"riders_{y}"].fillna(0) > 0]
        for grp, d in m.groupby("group"):
            gr.append({"group": grp, "year": y, "lines": len(d), "riders": int(d[f"riders_{y}"].sum()),
                       "trips": int(d[f"trips_{y}"].sum()),
                       "riders_per_trip": round(d[f"riders_{y}"].sum() / d[f"trips_{y}"].sum(), 2)})
    G = pd.DataFrame(gr)
    km_g = tab[tab.in_odb_riders].groupby("group")[["km_2024", "km_2025"]].sum()
    G = G.merge(km_g.reset_index(), on="group", how="left")
    write_csv(G, "groups_year.csv")
    a31 = G[G.group == "A31"].set_index("year")
    N.add("a31_lines", int(a31.loc[2025, "lines"]), "líneas", "Líneas del grupo A31 con viajeros (2025)", "Códigos que empiezan por A31.",
          [DS_RIDERS], S, "Llamarlas «líneas A31 (Barakaldo-Sestao-Santurtzi)», nunca «Margen Izquierda».")
    for y in (2022, 2025):
        N.add(f"a31_riders_{y}", int(a31.loc[y, "riders"]), "viajes", f"Viajes en las líneas A31 en {y}", "Suma de las líneas A31.", [DS_RIDERS], S)
        N.add(f"a31_riders_per_trip_{y}", float(a31.loc[y, "riders_per_trip"]), "viajes por expedición",
              f"Viajes por expedición programada en las líneas A31 ({y})", "Viajes / expediciones programadas de las líneas A31.",
              [DS_RIDERS, DS_TRIPS], S, "No es ocupación.")
    N.add("a31_riders_growth_2022_2025_pct", pct(a31.loc[2025, "riders"], a31.loc[2022, "riders"]), "%",
          "Crecimiento de viajes 2022-2025 en las líneas A31", "Mismo conjunto de líneas con viajeros.", [DS_RIDERS], S)
    N.add("a31_trips_growth_2022_2025_pct", pct(a31.loc[2025, "trips"], a31.loc[2022, "trips"]), "%",
          "Crecimiento de expediciones programadas 2022-2025 en las líneas A31", "Expediciones + refuerzos.", [DS_TRIPS], S)
    N.add("a31_km_growth_2024_2025_pct", pct(km_g.loc["A31", "km_2025"], km_g.loc["A31", "km_2024"]), "%",
          "Crecimiento de km recorridos 2024-2025 en las líneas A31", "Km por línea de las memorias 2024 y 2025.", [DS_MEM24, DS_MEM25], S)
    a31m = lm[lm.line.str.startswith("A31") & (lm.provincia == "BIZKAIA")].groupby("municipio").n_stops.sum().sort_values(ascending=False)
    N.add("a31_municipios", "; ".join(a31m.index), "municipios", "Municipios con paradas de las líneas A31",
          "Municipios de las paradas cuyas rutas tienen código A31xx, de más a menos paradas.", [DS_GEO], S,
          "Capa de paradas actual (2026); no es la residencia de quien viaja.")

    t = tab.set_index("line")
    for y in (2022, 2025):
        N.add(f"a3136_riders_{y}", int(t.loc["A3136", f"riders_{y}"]), "viajes", f"Viajes en la línea A3136 en {y}",
              "Bilbao-Barakaldo-Santurtzi.", [DS_RIDERS], S)
    N.add("a3136_riders_growth_2022_2025_pct", float(t.loc["A3136", "riders_growth_2022_2025_pct"]), "%", "Crecimiento de viajes A3136 2022-2025",
          "100 x (viajes 2025 / viajes 2022 - 1), línea A3136 (Bilbao-Barakaldo-Santurtzi).", [DS_RIDERS], S)
    N.add("a3136_trips_growth_2022_2025_pct", float(t.loc["A3136", "trips_growth_2022_2025_pct"]), "%",
          "Crecimiento de expediciones programadas A3136 2022-2025", "100 x (expediciones + refuerzos programados 2025 / 2022 - 1), línea A3136.", [DS_TRIPS], S)
    N.add("a3136_riders_per_trip_2025", float(t.loc["A3136", "riders_per_trip_2025"]), "viajes por expedición",
          "Viajes por expedición programada en la A3136 (2025)", "Viajes 2025 / expediciones + refuerzos programados 2025, línea A3136.", [DS_RIDERS, DS_TRIPS], S, "No es ocupación.")
    N.add("a3136_km_growth_2024_2025_pct", float(t.loc["A3136", "km_growth_2024_2025_pct"]), "%", "Crecimiento de km recorridos A3136 2024-2025",
          "100 x (km 2025 / km 2024 - 1), tablas de km por línea de las memorias.", [DS_MEM24, DS_MEM25], S)
    top = t[t.in_odb_riders].riders_per_trip_2025.sort_values(ascending=False)
    N.add("top_riders_per_trip_line_2025", top.index[0], "línea", "Línea con más viajes por expedición programada en 2025",
          "Máximo de riders_per_trip_2025 entre líneas con viajeros.", [DS_RIDERS, DS_TRIPS], S)
    N.add("top_riders_per_trip_value_2025", float(top.iloc[0]), "viajes por expedición", f"Viajes por expedición en {top.index[0]} (2025)",
          "Viajes 2025 / expediciones + refuerzos programados 2025 de esa línea.", [DS_RIDERS, DS_TRIPS], S, "No es ocupación.")
    big = t[(t.riders_2022 >= 200_000) & t.in_odb_riders]
    N.add("big_lines_count", int(len(big)), "líneas", "Líneas con 200.000 viajes o más en 2022", "Líneas con viajeros en ODB y al menos 200.000 viajes en 2022.", [DS_RIDERS], S)
    N.add("big_lines_median_riders_growth_2022_2025_pct", round(float(big.riders_growth_2022_2025_pct.median()), 2), "%",
          "Mediana del crecimiento de viajes 2022-2025 en las líneas grandes", "Líneas con >= 200.000 viajes en 2022.", [DS_RIDERS], S)
    N.add("big_lines_median_trips_growth_2022_2025_pct", round(float(big.trips_growth_2022_2025_pct.median()), 2), "%",
          "Mediana del crecimiento de expediciones programadas 2022-2025 en las líneas grandes", "Mismas líneas.", [DS_TRIPS], S)

    # map layers
    attrs = tab.set_index("line")
    feats = []
    for f in routes:
        p = f["properties"]
        ln = p["CodigoLinea"]
        a = attrs.loc[ln] if ln in attrs.index else None
        val = lambda k: (None if a is None or pd.isna(a[k]) else (float(a[k]) if not isinstance(a[k], str) else a[k]))  # noqa: E731
        feats.append({"type": "Feature", "geometry": {"type": f["geometry"]["type"],
                      "coordinates": geo.round_coords(f["geometry"]["coordinates"])},
                      "properties": {"line": ln, "group": ln[:3], "direction": p["Sentido"], "name": p["DenominacionLinea"],
                                     "concession": val("concession"), "in_odb_riders": bool(a["in_odb_riders"]) if a is not None else False,
                                     "riders_2025": val("riders_2025"), "riders_growth_2022_2025_pct": val("riders_growth_2022_2025_pct"),
                                     "riders_per_trip_2025": val("riders_per_trip_2025"), "km_2025": val("km_2025")}})
    (DERIVED / "routes.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": feats}, ensure_ascii=False,
                                                       separators=(",", ":")), encoding="utf-8")
    sf = [{"type": "Feature", "geometry": {"type": "Point", "coordinates": [r.lon, r.lat]},
           "properties": {"stop": r.stop, "name": r["name"], "ine": r.ine, "municipio": r.municipio, "lines": r.lines}}
          for _, r in st.iterrows()]
    (DERIVED / "stops.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": sf}, ensure_ascii=False,
                                                      separators=(",", ":")), encoding="utf-8")
    N.add("stops_count", int(len(st)), "paradas", "Paradas de Bizkaibus en la capa geográfica", "Elementos de la capa Paradas.", [DS_GEO], S)

    # ------------------------------------------------------------ IRPF context
    I = irpf.load(inp["irpf"]["path"])
    write_csv(I, "irpf_av111_2023.csv")
    by = I.set_index("municipio").base_per_return
    for m, k in [("SESTAO", "sestao"), ("GETXO", "getxo")]:
        N.add(f"irpf_base_per_return_2023_{k}", round(float(by[m]), 0), "€ por declaración",
              f"Base liquidable media por declaración en {m.title()} (IRPF 2023)", "BASE_LIQUIDABLE / NUMERO_DECLARACIONES, tabla AV111.",
              [DS_IRPF], S, "Compara municipios, no a quienes viajan en una línea.")
    check(round(by["SESTAO"]) == 20389 and round(by["GETXO"]) == 42814, f"AV111 check failed: Sestao {by['SESTAO']}, Getxo {by['GETXO']}")
    biz = I.base_liquidable.sum() / I.declaraciones.sum()
    N.add("irpf_base_per_return_2023_bizkaia", round(float(biz), 0), "€ por declaración", "Base liquidable media por declaración en Bizkaia (IRPF 2023)",
          "Suma de BASE_LIQUIDABLE / suma de declaraciones, todas las filas de AV111 incluida OTROS.", [DS_IRPF], S)
    N.add("irpf_getxo_vs_sestao_ratio_2023", round(float(by["GETXO"] / by["SESTAO"]), 2), "veces",
          "Base media por declaración de Getxo frente a Sestao (2023)", "Getxo / Sestao.", [DS_IRPF], S)
    return N
