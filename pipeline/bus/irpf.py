"""IRPF table AV111 (ejercicio 2023): taxable base per return by municipio.
Context only: it compares municipios, never the people who ride a line."""
from __future__ import annotations

import pandas as pd

from common import check, count, es_decimal, read_semicolon

COLS = {"EJERCICIO": "year", "CODIGO_INE_MUNICIPIO": "ine", "MUNICIPIO": "municipio",
        "NUMERO_HABITANTES": "habitantes", "NUMERO_DECLARACIONES": "declaraciones",
        "BASE_LIQUIDABLE": "base_liquidable"}


def load(path) -> pd.DataFrame:
    hdr, body = read_semicolon(path.read_bytes())
    names = [h.split("/", 1)[-1].strip() for h in hdr]
    idx = {}
    for k in COLS:
        check(k in names, f"AV111: column {k} missing (header change?) in {names}")
        idx[COLS[k]] = names.index(k)
    recs = []
    for r in body:
        code = r[idx["ine"]].strip()
        rec = {"year": count(r[idx["year"]]), "municipio": r[idx["municipio"]].strip(),
               "habitantes": count(r[idx["habitantes"]]), "declaraciones": count(r[idx["declaraciones"]]),
               "base_liquidable": es_decimal(r[idx["base_liquidable"]])}
        # codes come as ="48001" (Excel formula quoting); the OTROS row has NULL
        if code == "NULL":
            rec["ine"] = None
        else:
            c = code.replace("=", "").replace('"', "")
            check(c.isdigit() and len(c) == 5 and c.startswith("48"), f"AV111: odd municipio code {code!r}")
            rec["ine"] = c
        recs.append(rec)
    df = pd.DataFrame(recs)
    check((df["year"] == 2023).all(), "AV111: file is not ejercicio 2023")
    check(df["ine"].dropna().is_unique, "AV111: duplicated municipio")
    check(df["ine"].isna().sum() == 1, "AV111: expected exactly one OTROS row")
    df["base_per_return"] = df["base_liquidable"] / df["declaraciones"]
    return df
