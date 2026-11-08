"""Riders (viajes: one per validation/boarding) per line, month and ticket type, 2020-01 to the last
published quarter. Input: the ODB `bizkaibus` "Personas viajeras por tipo de título" resources."""
from __future__ import annotations

import json
import re

import pandas as pd

from common import check, count, read_semicolon

# Canonical ticket column -> ticket family shown in the charts. Unknown columns stop the run.
TICKETS = {
    "CREDITRANS": "Creditrans", "CREDITRANS_F20": "Creditrans", "CREDITRANS_F50": "Creditrans",
    "GIZATRANS": "Gizatrans", "GIZATRANS_20": "Gizatrans", "GIZATRANS_50": "Gizatrans",
    "BBCARD_24": "Bilbao Bizkaia Card", "BBCARD_48": "Bilbao Bizkaia Card", "BBCARD_72": "Bilbao Bizkaia Card",
    "GAZTE_70": "Gazte 70 / Gazte Oro", "GAZTE_70_F20": "Gazte 70 / Gazte Oro", "GAZTE_70_F50": "Gazte 70 / Gazte Oro",
    "GORO": "Gazte 70 / Gazte Oro", "GORO_F20": "Gazte 70 / Gazte Oro", "GORO_F50": "Gazte 70 / Gazte Oro",
    "B50": "Bidai 50 / 70 / Oro", "B50_F20": "Bidai 50 / 70 / Oro", "B50_F50": "Bidai 50 / 70 / Oro",
    "B70": "Bidai 50 / 70 / Oro", "B70_F20": "Bidai 50 / 70 / Oro", "B70_F50": "Bidai 50 / 70 / Oro",
    "BORO": "Bidai 50 / 70 / Oro", "BORO_F20": "Bidai 50 / 70 / Oro", "BORO_F50": "Bidai 50 / 70 / Oro",
    "BAT": "BAT / MUGI", "BAT_F20": "BAT / MUGI", "BAT_F50": "BAT / MUGI",
    "BAT_BEREZI": "BAT / MUGI", "BAT_BEREZI_F20": "BAT / MUGI", "BAT_BEREZI_F50": "BAT / MUGI",
    "MUGI": "BAT / MUGI", "MUGI_F20": "BAT / MUGI", "MUGI_F50": "BAT / MUGI",
    "OCASIONAL": "Billete ocasional", "FAMILIA_NUMEROSA": "Billete ocasional",
    "MENORES_DE_6_ANOS": "Otros", "ACOMPANANTE_INVIDENTE_PMRS": "Otros",
    "ACOMPANANTE_GRATIS_INVIDENTE_PMRS": "Otros", "METRO": "Otros", "PUP_AVERIADO": "Otros", "EMPRESA": "Otros",
}
BIDAI = [k for k, v in TICKETS.items() if v == "Bidai 50 / 70 / Oro"]
KEYS = {"EJERCICIO": "year", "MES": "month", "CODIGO": "line", "CODIGO_LINEA": "line",
        "LINEA": "name", "NOMBRE_LINEA": "name", "TOTAL": "total"}
ALIASES = {"B_50": "B50"}


def canon(h: str) -> str:
    """'B 50/B 50' -> B50, 'LINEAREN_KODEA/CODIGO_LINEA' -> CODIGO_LINEA, 'T.M MATXURA/PUP AVERIADO' -> PUP_AVERIADO."""
    h = h.strip().lstrip("﻿")
    if "/" in h:
        a, b = h.split("/", 1)
        h = b if b.strip() else a
    h = re.sub(r"[^A-Z0-9]+", "_", h.upper()).strip("_")
    return ALIASES.get(h, h)


def map_header(hdr: list[str], where: str) -> list[str]:
    out = []
    for h in hdr:
        c = canon(h)
        if c == "" and h.strip() == "":
            out.append("_empty")
            continue
        c = KEYS.get(c, c)
        check(c in KEYS.values() or c in TICKETS,
              f"{where}: unknown riders column {h!r} -> {c!r} (header change? map it in riders.TICKETS)")
        out.append(c)
    check(len(set(out)) == len(out), f"{where}: duplicated column after normalising: {out}")
    for k in ("year", "month", "line", "name"):
        check(k in out, f"{where}: missing key column {k}")
    return out


def parse_rows(hdr: list[str], body: list[list], where: str) -> pd.DataFrame:
    cols = map_header(hdr, where)
    recs = []
    for i, r in enumerate(body):
        check(len(r) == len(cols), f"{where} row {i + 2}: {len(r)} cells vs {len(cols)} columns")
        d = dict(zip(cols, r))
        rec = {"year": count(d["year"]), "month": count(d["month"]), "line": str(d["line"]).strip(),
               "name": str(d["name"]).strip()}
        tickets = {c: count(d[c]) for c in cols if c in TICKETS}
        rec.update(tickets)
        rec["riders"] = sum(tickets.values())
        if "total" in d:
            tot = count(d["total"])
            check(tot == rec["riders"],
                  f"{where} row {i + 2} {rec['line']} {rec['year']}-{rec['month']}: ticket columns sum "
                  f"{rec['riders']} != TOTAL {tot} (number format trap?)")
        recs.append(rec)
    return pd.DataFrame(recs)


def load_one(item: dict) -> pd.DataFrame:
    where = item["path"].name
    if item["source"] == "datastore":
        res = json.loads(item["path"].read_text(encoding="utf-8"))["result"]
        hdr = [f["id"] for f in res["fields"] if f["id"] != "_id"]
        body = [[rec[h] for h in hdr] for rec in res["records"]]
    else:
        hdr, body = read_semicolon(item["path"].read_bytes())
    df = parse_rows(hdr, body, where)
    check((df["year"] == item["year"]).all(), f"{where}: EJERCICIO differs from the resource title year")
    months = set(df["month"])
    want = set(range(item["m0"], item["m1"] + 1))
    check(months == want, f"{where}: months {sorted(months)} but title says {sorted(want)}")
    dup = df.duplicated(["year", "month", "line"])
    check(not dup.any(), f"{where}: duplicated line-month rows {df[dup][['month', 'line']].values.tolist()[:5]}")
    check(df["line"].str.match(r"^A\d{4}$").all(), f"{where}: odd line codes {set(df['line']) - set(df[df['line'].str.match(r'^A[0-9]{4}$')]['line'])}")
    df["source_resource"] = item["resource_id"]
    df["has_total_column"] = "TOTAL" in [canon(h) for h in hdr]
    return df


def load(items: list[dict], datastore_totals: dict[str, int] | None = None) -> pd.DataFrame:
    frames = []
    for it in sorted(items, key=lambda x: (x["year"], x["m0"])):
        df = load_one(it)
        if datastore_totals is not None:
            check(datastore_totals[it["resource_id"]] == len(df),
                  f"{it['path'].name}: CSV has {len(df)} rows, datastore has {datastore_totals[it['resource_id']]} "
                  f"(stale CSV snapshot?)")
        frames.append(df)
    df = pd.concat(frames, ignore_index=True).fillna({k: 0 for k in TICKETS})
    for k in TICKETS:
        if k in df:
            df[k] = df[k].astype("int64")
    ym = df.groupby(["year", "month"])["source_resource"].nunique()
    check((ym == 1).all(), f"a month appears in two resources: {ym[ym > 1].index.tolist()}")
    dup = df.duplicated(["year", "month", "line"])
    check(not dup.any(), "duplicated line-month rows across resources")
    # no gaps: every month from the first to the last
    months = pd.period_range(f"{df.year.min()}-01", f"{df.year.max()}-{df[df.year == df.year.max()].month.max():02d}", freq="M")
    have = {(p.year, p.month) for p in months}
    got = set(zip(df.year, df.month))
    check(have == got, f"missing months {sorted(have - got)}")
    return df
