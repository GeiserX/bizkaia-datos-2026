"""Programmed trips (expediciones programadas + refuerzos programados) per line and year, 2021-2026.

trips = NUMERO_DIAS x (IDAS_AL_DIA + VUELTAS_AL_DIA), summed over season x day-type rows.
These are the January timetable for the year: changes made during the year are not in them
(the memoria km are the realised-service measure). The "realizadas" files are never read."""
from __future__ import annotations

import re

import pandas as pd

from common import check, count, read_semicolon

COLS = {"EJERCICIO": "year", "CODIGO_LINEA": "line", "LINEA": "name", "NOMBRE_LINEA": "name",
        "TEMPORADA": "season", "REFUERZO": "season", "TIPO_DIA": "day_type", "NUMERO_DIAS": "days",
        "EXPEDICIONES_AL_DIA": "per_day", "REFUERZOS_AL_DIA": "per_day",
        "TOTAL_EXPEDICIONES": "total", "TOTAL_REFUERZOS": "total",
        "IDAS_AL_DIA": "out_per_day", "TOTAL_IDAS": "out_total",
        "VUELTAS_AL_DIA": "back_per_day", "TOTAL_VUELTAS": "back_total"}
DAY_TYPES = {"Laborable", "Sabado", "Festivo", "Lunes a Jueves", "Viernes"}


def canon(h: str) -> str:
    h = h.strip().lstrip("﻿")
    if "/" in h:
        h = h.split("/", 1)[1] or h.split("/", 1)[0]
    return re.sub(r"[^A-Z0-9]+", "_", h.upper()).strip("_")


def load_one(item: dict) -> pd.DataFrame:
    where = item["path"].name
    hdr, body = read_semicolon(item["path"].read_bytes())
    cols = []
    for h in hdr:
        c = canon(h)
        if c == "":
            cols.append("_empty")
            continue
        check(c in COLS, f"{where}: unknown trips column {h!r} (header change?)")
        cols.append(COLS[c])
    for k in ("year", "line", "name", "season", "day_type", "days", "out_per_day", "back_per_day"):
        check(k in cols, f"{where}: missing column {k}")
    recs = []
    for i, r in enumerate(body):
        check(len(r) == len(cols), f"{where} row {i + 2}: {len(r)} cells vs {len(cols)}")
        d = dict(zip(cols, r))
        rec = {"year": count(d["year"]), "line": d["line"].strip(), "name": d["name"].strip(),
               "season": d["season"].strip(), "day_type": d["day_type"].strip(), "days": count(d["days"]),
               "out_per_day": count(d["out_per_day"]), "back_per_day": count(d["back_per_day"])}
        rec["trips"] = rec["days"] * (rec["out_per_day"] + rec["back_per_day"])
        w = f"{where} row {i + 2} {rec['line']}"
        check(rec["day_type"] in DAY_TYPES, f"{w}: unknown day type {rec['day_type']!r}")
        if "per_day" in d:
            check(count(d["per_day"]) == rec["out_per_day"] + rec["back_per_day"], f"{w}: per-day != idas+vueltas")
        if "total" in d:
            check(count(d["total"]) == rec["trips"], f"{w}: TOTAL != days x per-day")
        if "out_total" in d:
            check(count(d["out_total"]) == rec["days"] * rec["out_per_day"], f"{w}: TOTAL IDAS mismatch")
            check(count(d["back_total"]) == rec["days"] * rec["back_per_day"], f"{w}: TOTAL VUELTAS mismatch")
        recs.append(rec)
    df = pd.DataFrame(recs)
    check((df["year"] == item["year"]).all(), f"{where}: EJERCICIO differs from the title year {item['year']}")
    check(df["line"].str.match(r"^A\d{4}$").all(), f"{where}: odd line codes")
    dup = df.duplicated(["line", "season", "day_type"])
    check(not dup.any(), f"{where}: duplicated line x season x day-type rows: {df[dup].head().values.tolist()}")
    df["kind"] = item["kind"]
    df["source_resource"] = item["resource_id"]
    return df


def load(items: list[dict]) -> pd.DataFrame:
    seen = {}
    for it in items:
        key = (it["kind"], it["year"])
        check(key not in seen, f"two programmed-trip resources for {key}: {seen.get(key)} and {it['resource_id']}")
        seen[key] = it["resource_id"]
    years = sorted({y for _, y in seen})
    for y in years:
        check(("exp", y) in seen and ("ref", y) in seen, f"year {y} lacks the Expediciones or Refuerzos file")
    df = pd.concat([load_one(it) for it in items], ignore_index=True)
    # a line's season x day-type days can never add up to more than the year (school and weekday-only
    # lines add up to less, so 'less' is fine; 'more' means duplicated or overlapping rows).
    ex = df[df.kind == "exp"]
    days = ex.groupby(["year", "line"])["days"].sum().reset_index()
    days["want"] = days["year"].map(lambda y: 366 if y % 4 == 0 else 365)
    days["full_year"] = days["days"] == days["want"]
    bad = days[days["days"] > days["want"]]
    check(bad.empty, f"timetable days exceed the year length (double-counted rows?): {bad.head().values.tolist()}")
    return df, days


def per_line_year(df: pd.DataFrame) -> pd.DataFrame:
    t = df.pivot_table(index=["year", "line"], columns="kind", values="trips", aggfunc="sum", fill_value=0)
    t = t.reset_index().rename(columns={"exp": "trips_programmed", "ref": "trips_refuerzos"})
    t["trips_total"] = t["trips_programmed"] + t["trips_refuerzos"]
    names = df.sort_values("kind").drop_duplicates(["year", "line"])[["year", "line", "name"]]
    return t.merge(names, on=["year", "line"], how="left")
