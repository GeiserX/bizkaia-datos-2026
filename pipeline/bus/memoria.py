"""Parse the DFB 'Memoria Servicio Bizkaibus' PDFs (2024, 2025): km actually driven and riders per line and
concession, the official system totals (all 6 concessions) and the fleet counts.

Text comes from `pdftotext -layout` (poppler). Every per-concession table is re-added and must equal
its printed TOTAL, so a row lost to a line wrap stops the run."""
from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pandas as pd

from common import check, es_decimal

CONCESSIONS = {  # keyword in the PDF -> name we use
    "BUSTURIALDEA": "Busturialdea-Lea Artibai", "ENKARTERRI": "Enkarterri",
    "EZKERRALDEA": "Ezkerraldea-Meatzaldea", "NERBIOI": "Nerbioi-Arratia-Durangaldea",
    "TXORIERRI": "Txorierri-Mungialdea", "URIBE": "Uribe-Kosta y Margen Izquierda-UPV",
}
NUM = r"(\d+(?:\.\d{3})*(?:,\d+)?)"  # some cells have no thousands dots (371500)
ROW = re.compile(r"^\s*(A\d{4})\s+(.*?)\s+" + NUM + r"\s*$")
OTHER = re.compile(r"^\s+(Otros)\s+" + NUM + r"\s*$")  # unattributed riders, 2024 Enkarterri: 104
TOTAL = re.compile(r"^\s*TOTAL\s+" + NUM + r"\s*$")
FLEET = re.compile(r"autobuses de la flota Bizkaibus a (\d\d/\d\d/\d{4}):\s*([\d\.]+) autobuses")


def text(pdf: Path) -> str:
    exe = shutil.which("pdftotext")
    check(exe is not None, "pdftotext (poppler) is required: brew install poppler")
    out = subprocess.run([exe, "-layout", str(pdf), "-"], capture_output=True, check=True)
    return out.stdout.decode("utf-8")


def concession_of(s: str) -> str | None:
    for k, v in CONCESSIONS.items():
        if k in s.upper():
            return v
    return None


def comparativa(t: str, year: int) -> pd.DataFrame:
    """'COMPARATIVA {y-1}-{y} VIAJES Y KILOMETROS': riders and km per concession for two years."""
    i = t.find(f"COMPARATIVA {year - 1}-{year} VIAJES Y KILOMETROS")
    check(i >= 0, f"memoria {year}: comparativa table not found")
    sec = t[i:t.find("De los datos anteriores", i)].splitlines()
    rows, block = [], None
    three = re.compile(r"^(.*?)\s+" + NUM + r"\s+" + NUM + r"\s+(\d+,\d+)\s*$")
    for j, line in enumerate(sec):
        if "VIAJEROS" in line and "CONCESI" in line:
            block = "riders"
        elif "KM RECORRIDOS" in line:
            block = "km"
        m = three.match(line)
        if not m or block is None:
            continue
        name = m.group(1).strip()
        conc = "TOTAL" if name == "TOTAL" else (concession_of(name) or concession_of(sec[j - 1]))
        check(conc is not None, f"memoria {year}: comparativa row without concession: {line!r}")
        rows.append({"block": block, "concession": conc, year - 1: es_decimal(m.group(2)),
                     year: es_decimal(m.group(3)), "pct": es_decimal(m.group(4))})
    df = pd.DataFrame(rows)
    for b in ("riders", "km"):
        part = df[(df.block == b) & (df.concession != "TOTAL")]
        tot = df[(df.block == b) & (df.concession == "TOTAL")]
        check(len(part) == 6 and len(tot) == 1, f"memoria {year} comparativa {b}: {len(part)} concessions")
        for y in (year - 1, year):
            check(abs(part[y].sum() - tot[y].iloc[0]) <= 3, f"memoria {year} comparativa {b} {y}: rows != TOTAL")
    return df


def per_line(t: str, year: int, block: str) -> pd.DataFrame:
    if block == "km":
        a, b = f"KILOMETROS {year} POR CONCESIONARIA", f"VIAJES {year} POR CONCESIONARIA"
    else:
        a, b = f"VIAJES {year} POR CONCESIONARIA", "5. SERVICIO DE ATEN"
    i = t.find(a)
    check(i >= 0, f"memoria {year}: {a} not found")
    lines = t[i:t.find(b, i + 1)].splitlines()
    conc, rows, totals = None, [], {}
    for line in lines:
        if conc is None and not ROW.match(line):
            conc = concession_of(line) or conc
            continue
        m = ROW.match(line)
        if m:
            check(conc is not None, f"memoria {year} {block}: line row before any concession: {line!r}")
            rows.append({"year": year, "concession": conc, "line": m.group(1),
                         "name_memoria": m.group(2).strip(), block: es_decimal(m.group(3))})
            continue
        m = OTHER.match(line)
        if m:
            check(conc is not None, f"memoria {year} {block}: 'Otros' row before any concession")
            rows.append({"year": year, "concession": conc, "line": "OTROS", "name_memoria": "Otros",
                         block: es_decimal(m.group(2))})
            continue
        check(not re.match(r"^\s*A\d{4}\b", line), f"memoria {year} {block}: unparsed line row {line!r}")
        m = TOTAL.match(line)
        if m:
            check(conc is not None, f"memoria {year} {block}: TOTAL before concession")
            totals[conc] = es_decimal(m.group(1))
            conc = None
    df = pd.DataFrame(rows)
    check(set(totals) == set(CONCESSIONS.values()), f"memoria {year} {block}: concessions found {sorted(totals)}")
    for c, tot in totals.items():
        s = df[df.concession == c][block].sum()
        check(abs(s - tot) < 1.0, f"memoria {year} {block} {c}: rows add to {s} but TOTAL says {tot}")
    check(not df.duplicated(["concession", "line"]).any() and not df[df.line != "OTROS"].duplicated(["line"]).any(), f"memoria {year} {block}: a line appears twice")
    return df, totals


def fleet(t: str) -> dict[str, int]:
    return {d: int(n.replace(".", "")) for d, n in FLEET.findall(t)}


def load(paths: dict) -> dict:
    out = {"lines": [], "comparativa": {}, "fleet": {}, "conc_totals": {}}
    for y in (2024, 2025):
        t = text(paths[y])
        km, km_tot = per_line(t, y, "km")
        rd, rd_tot = per_line(t, y, "riders")
        kl, rl = set(km.line) - {"OTROS"}, set(rd.line) - {"OTROS"}
        check(kl == rl, f"memoria {y}: km and riders tables list different lines {kl ^ rl}")
        df = km.merge(rd[["year", "concession", "line", "riders"]], on=["year", "concession", "line"], how="outer")
        out["lines"].append(df)
        comp = comparativa(t, y)
        out["comparativa"][y] = comp
        for c in CONCESSIONS.values():  # the per-line tables agree with the comparativa table
            cr = comp[(comp.block == "riders") & (comp.concession == c)][y].iloc[0]
            ck = comp[(comp.block == "km") & (comp.concession == c)][y].iloc[0]
            check(abs(cr - rd_tot[c]) <= 1, f"memoria {y} {c}: riders per-line TOTAL {rd_tot[c]} vs comparativa {cr}")
            check(abs(ck - km_tot[c]) <= 1, f"memoria {y} {c}: km per-line TOTAL {km_tot[c]} vs comparativa {ck}")
        out["fleet"].update(fleet(t))
    out["lines"] = pd.concat(out["lines"], ignore_index=True)
    return out
