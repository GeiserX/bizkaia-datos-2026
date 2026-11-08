"""Births with REGA farm codes (ODB, ejercicio 2023..2025): an independent dairy proxy.

A farm is a REGA code (EXPLOTACION_NACIMIENTO). Dairy proxy = farms with >= 10 Frisona calves born in
the year. Only aggregates leave this script; no REGA code or animal ID is written to any output.
"""
from __future__ import annotations

from collections import Counter

import pandas as pd

from common import Numbers, check, check_manifest, code3, pct, read_semicolon_csv, write_csv

SCRIPT = "pipeline/rural/births.py"
DS = "ODB explotaciones-ganaderas (Nacimientos de ganado, resource {rid})"
HEADER = [
    "UDALERRIA_KODEA/CODIGO_MUNICIPIO", "UDALERRIA/MUNICIPIO", "EKITALDIA/EJERCICIO",
    "ANIMALIA-IDENTIFIKAZIOA/IDENTIFICACION_ANIMAL", "NEIE_ESPEZIE_KODEA/CODIGO_RIIA_ESPECIE", "ESPEZIE/ESPECIE",
    "JAIOTZA_USTIAPENA/EXPLOTACION_NACIMIENTO", "JAIOTZA-DATA/FECHA_NACIMIENTO", "NEIE_SEXUA_KODEA/CODIGO_SEXO_RIIA",
    "SEXUA/SEXO", "ARRAZA_KODEA/CODIGO_RAZA", "ARRAZA/RAZA",
]
COLS = ["codigo", "municipio", "ejercicio", "animal", "cod_especie", "especie", "rega", "fecha", "cod_sexo", "sexo",
        "cod_raza", "raza"]
YEARS = [2023, 2024, 2025]
MIN_FRISONA = 10
NATIVE = ["TERREÑA", "MONCHINA", "PIRENAICA", "BETIZU"]
MESTIZO = "CONJUNTO MESTIZO"


def load(paths: dict[int, object]) -> pd.DataFrame:
    frames = []
    for year, path in sorted(paths.items()):
        check_manifest(path)
        where = f"nacimientos ej{year} ({path.name})"
        df = pd.DataFrame(read_semicolon_csv(path, HEADER, where), columns=COLS).apply(lambda s: s.str.strip())
        # Trap: the 2023 and 2024 files share one name (_20250529). The modal EJERCICIO must be the
        # year we pinned, so the same extraction can never fill two year slots.
        modal = int(df.ejercicio.value_counts().index[0])
        check(modal == year, f"{where}: modal EJERCICIO {modal}, expected {year} (duplicate or swapped extraction?)")
        check(df.fecha.str.match(r"^\d{4}-\d{2}-\d{2}$").all(), f"{where}: birth date format changed")
        check(df.rega.str.match(r"^ES\d{12}$").all(), f"{where}: REGA code format changed")
        df["year"] = year
        df["raza"] = df.raza.str.upper()
        df["codigo"] = df.codigo.map(code3)
        frames.append(df)
    return pd.concat(frames, ignore_index=True)


def run(paths: dict[int, object], rids: dict[int, str], karrantza_code: str, N: Numbers) -> dict:
    df = load(paths)
    ds_all = [DS.format(rid=rids[y]) for y in YEARS]
    # Keep births of the ejercicio year only (late registrations of earlier years sit in later files),
    # and one row per animal ID.
    b = df[(df.fecha.str[:4] == df.year.astype(str))]
    dup = b.duplicated(subset=["year", "animal"])
    dups = b[dup].groupby("year").size().to_dict()
    b = b[~dup]
    cattle = b[b.especie == "Bovinos"]
    check(len(cattle) > 10000, "fewer than 10,000 calves a year: species label changed?")

    rows, cohort = [], {}
    fr_by_farm = {y: cattle[(cattle.year == y) & (cattle.raza == "FRISONA")].groupby("rega").size() for y in YEARS}
    all_by_farm = {y: cattle[cattle.year == y].groupby("rega").size() for y in YEARS}
    for y in YEARS:
        c = cattle[cattle.year == y]
        q4 = (c.fecha.str[5:7].astype(int) >= 10).mean()
        proxy = set(fr_by_farm[y][fr_by_farm[y] >= MIN_FRISONA].index)
        cohort[y] = proxy
        on_proxy = c[c.rega.isin(proxy)]
        row = {"ejercicio": y, "calves": len(c), "farms_with_calves": c.rega.nunique(),
               "frisona_calves": int((c.raza == "FRISONA").sum()),
               "frisona_calves_karrantza": int(((c.raza == "FRISONA") & (c.codigo == karrantza_code)).sum()),
               "dairy_proxy_farms": len(proxy),
               "dairy_proxy_calves": len(on_proxy),
               "dairy_proxy_mestizo_share_pct": round(100 * (on_proxy.raza == MESTIZO).mean(), 1),
               "q4_share_pct": round(100 * q4, 1), "duplicate_animal_ids_dropped": int(dups.get(y, 0))}
        for n in NATIVE:
            row[f"native_{n.lower()}"] = int((c.raza == n).sum())
        row["native_total"] = sum(row[f"native_{n.lower()}"] for n in NATIVE)
        rows.append(row)
    S = {r["ejercicio"]: r for r in rows}

    # Lag check: cattle births are registered promptly. If Q4 share falls well below the other years,
    # the newest file is incomplete and any 2025 comparison is void.
    q4s = [S[y]["q4_share_pct"] for y in YEARS]
    check(max(q4s) - min(q4s) < 2.0, f"cattle Q4 birth share differs by >2 points across years {q4s}: registration lag")

    # What the 2023 dairy-proxy farms did in 2025.
    base = cohort[2023]
    fate = Counter()
    for f in base:
        n_fr, n_all = int(fr_by_farm[2025].get(f, 0)), int(all_by_farm[2025].get(f, 0))
        fate["still_proxy" if n_fr >= MIN_FRISONA else "fewer_frisona" if n_fr > 0 else
             "calves_no_frisona" if n_all > 0 else "no_calves"] += 1
    mest_fixed = {}
    for y in YEARS:
        on = cattle[(cattle.year == y) & cattle.rega.isin(base)]
        mest_fixed[y] = round(100 * (on.raza == MESTIZO).mean(), 1)
        S[y]["cohort2023_mestizo_share_pct"] = mest_fixed[y]
        S[y]["cohort2023_calves"] = len(on)
    write_csv("births_summary.csv", rows)
    write_csv("births_cohort2023_fate.csv", [{"fate_in_2025": k, "farms": v} for k, v in sorted(fate.items())])

    breeds = cattle.groupby(["year", "raza"]).size().unstack(0, fill_value=0)
    breeds = breeds[breeds.sum(axis=1) >= 30].sort_values(2025, ascending=False)
    write_csv("births_cattle_breeds.csv", [{"raza": r, **{f"calves_{y}": int(breeds.loc[r, y]) for y in YEARS}}
                                            for r in breeds.index])

    cav = ("Nacimientos por año de nacimiento = ejercicio, un registro por crotal. Fichero de 2025 extraído el "
           "2026-02-15; en bovino no hay retraso de registro apreciable (cuota del cuarto trimestre "
           f"{q4s[0]} / {q4s[1]} / {q4s[2]} %).")
    for y in YEARS:
        N.add(f"rural.births.dairy_proxy_farms.{y}", S[y]["dairy_proxy_farms"], "explotaciones REGA",
              f"Explotaciones con {MIN_FRISONA} o más terneros Frisona nacidos en {y}",
              f"Códigos REGA distintos con ≥{MIN_FRISONA} nacimientos de raza FRISONA en el año.", ds_all, SCRIPT,
              "Indicador indirecto de explotación lechera (fuente independiente del registro). " + cav)
        N.add(f"rural.births.frisona_calves.{y}", S[y]["frisona_calves"], "terneros",
              f"Terneros Frisona nacidos en Bizkaia en {y}", "Nacimientos de bovino de raza FRISONA.", ds_all, SCRIPT, cav)
        N.add(f"rural.births.calves.{y}", S[y]["calves"], "terneros", f"Terneros nacidos en Bizkaia en {y}",
              "Todos los nacimientos de bovino del año.", ds_all, SCRIPT, cav)
        N.add(f"rural.births.cohort2023_mestizo_share.{y}", S[y]["cohort2023_mestizo_share_pct"], "%",
              f"Cuota de terneros cruzados en las explotaciones lecheras de 2023, año {y}",
              "Terneros «Conjunto Mestizo» / todos los terneros nacidos en el año en las explotaciones REGA que en 2023 "
              f"tuvieron ≥{MIN_FRISONA} terneros Frisona.", ds_all, SCRIPT,
              "Si las granjas pasaran a cruzar con toros de carne, esta cuota subiría mucho. " + cav)
        for n in NATIVE:
            N.add(f"rural.births.native_{n.lower()}.{y}", S[y][f"native_{n.lower()}"], "terneros",
                  f"Terneros de raza {n.capitalize()} nacidos en {y}", f"Nacimientos de bovino de raza {n}.",
                  ds_all, SCRIPT, cav)
        N.add(f"rural.births.native_total.{y}", S[y]["native_total"], "terneros",
              f"Terneros de razas autóctonas (Terreña, Monchina, Pirenaica, Betizu) nacidos en {y}",
              "Suma de nacimientos de las cuatro razas.", ds_all, SCRIPT,
              "La lista de razas autóctonas vascas es nuestra selección; Pirenaica domina la suma. " + cav)
    N.add("rural.births.frisona_karrantza.2025", S[2025]["frisona_calves_karrantza"], "terneros",
          "Terneros Frisona nacidos en Karrantza en 2025", "Nacimientos FRISONA con código municipal de Karrantza.",
          ds_all, SCRIPT, cav)
    N.add("rural.births.dairy_proxy_farms.change_2023_2025_pct",
          pct(S[2023]["dairy_proxy_farms"], S[2025]["dairy_proxy_farms"]), "%",
          "Variación de explotaciones con ≥10 terneros Frisona, 2023-2025", "(2025 − 2023) / 2023.", ds_all, SCRIPT, cav)
    N.add("rural.births.frisona_calves.change_2023_2025_pct",
          pct(S[2023]["frisona_calves"], S[2025]["frisona_calves"]), "%",
          "Variación de terneros Frisona, 2023-2025", "(2025 − 2023) / 2023.", ds_all, SCRIPT, cav)
    for k in ("still_proxy", "fewer_frisona", "calves_no_frisona", "no_calves"):
        N.add(f"rural.births.cohort2023_fate_2025.{k}", int(fate[k]), "explotaciones REGA",
              {"still_proxy": "Explotaciones lecheras de 2023 que siguen con ≥10 terneros Frisona en 2025",
               "fewer_frisona": "…con entre 1 y 9 terneros Frisona en 2025",
               "calves_no_frisona": "…con terneros pero ninguno Frisona en 2025",
               "no_calves": "…sin ningún ternero en 2025"}[k],
              f"Destino en 2025 de las {len(base)} explotaciones REGA con ≥{MIN_FRISONA} terneros Frisona en 2023.",
              ds_all, SCRIPT, "«Sin terneros» no prueba cierre: puede ser venta de vacas o pausa. " + cav)
    return {"summary": rows, "fate": dict(fate)}
