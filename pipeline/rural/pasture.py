"""Declaración anual de superficies (ODB), ejercicio 2021..2025: declared pasture, as a flat contrast.

Crop labels change every year (new CAP from 2023, full relabel in 2025), so labels are mapped to groups
by keyword. Every label and its group is written to superficies_labels.csv so the mapping can be audited.
"""
from __future__ import annotations

from collections import defaultdict

from common import Numbers, check, check_manifest, decimal_comma, pct, read_semicolon_csv, write_csv

SCRIPT = "pipeline/rural/pasture.py"
DS = "ODB declaracion-superficies (Declaración anual de superficies, resource {rid})"
HEADER = ["KODEA/CODIGO", "UDALERRIA/MUNICIPIO", "EKITALDIA/EJERCICIO", "LABORE MOTA/TIPO CULTIVO",
          "AITORTUTAKO AZALERA (HA)/SUPERFICIE DECLARADA (HA)"]
GROUPS = [  # first match wins
    ("forestal", ["FOREST", "PINO", "CONIFER", "EUCAL", "FRONDOS", "CASTAÑO"]),
    ("pasto", ["PAST", "PRADERA", "RAYGRASS", "RAY", "TREBOL", "TRÉBOL", "FESTUCA", "DACTILO"]),
    ("viña", ["VIÑ", "TXAKOL"]),
    ("forraje_cereal", ["MAIZ", "MAÍZ", "AVENA", "VEZA", "TRIGO", "CEBADA", "TRITICALE", "FORRAJ"]),
]
YEARS = [2021, 2022, 2023, 2024, 2025]


def group(label: str) -> str:
    t = label.upper()
    for g, keys in GROUPS:
        if any(k in t for k in keys):
            return g
    return "otros"


def run(paths: dict[int, object], rids: dict[int, str], N: Numbers) -> dict:
    tot = defaultdict(lambda: defaultdict(float))
    labels = defaultdict(lambda: defaultdict(float))
    for y, path in sorted(paths.items()):
        check_manifest(path)
        where = f"superficies ej{y} ({path.name})"
        rows = read_semicolon_csv(path, HEADER, where)
        ej = {r[2].strip() for r in rows}
        check(ej == {str(y)}, f"{where}: EJERCICIO {sorted(ej)} expected {y}")
        for r in rows:
            ha = decimal_comma(r[4], where)
            lab = r[3].strip()
            tot[y][group(lab)] += ha
            tot[y]["total"] += ha
            labels[lab][y] += ha
    out = [{"ejercicio": y, **{g: round(tot[y][g], 1) for g in ("pasto", "forraje_cereal", "forestal", "viña", "otros", "total")}}
           for y in YEARS]
    write_csv("superficies_groups.csv", out)
    write_csv("superficies_labels.csv", sorted(
        [{"label": lab, "group": group(lab), **{f"ha_{y}": round(v.get(y, 0.0), 2) for y in YEARS}} for lab, v in labels.items()],
        key=lambda r: (r["group"], -r["ha_2025"])))
    P = {r["ejercicio"]: r["pasto"] for r in out}
    check(all(20000 < v < 40000 for v in P.values()), f"pasture outside a sane range: {P}")
    ds = [DS.format(rid=rids[y]) for y in YEARS]
    cav = ("Las etiquetas de cultivo cambian con la nueva PAC (2023) y se reescriben en 2025; el pasto se agrupa por "
           f"palabras clave (ver superficies_labels.csv). Hay un escalón 2022→2023 ({pct(P[2022], P[2023]):+.1f} %) "
           f"y un salto 2024→2025 ({pct(P[2024], P[2025]):+.1f} %) que coinciden con esos cambios de etiquetas.")
    for y in YEARS:
        N.add(f"rural.pasture_ha.{y}", round(P[y]), "ha", f"Superficie de pasto declarada en Bizkaia, ejercicio {y}",
              "Suma de SUPERFICIE DECLARADA (ha) de las etiquetas de pasto, pradera y forrajeras de prado.", ds, SCRIPT, cav)
    N.add("rural.pasture_ha.change_2021_2025_pct", pct(P[2021], P[2025]), "%", "Variación del pasto declarado 2021-2025",
          "(2025 − 2021) / 2021.", ds, SCRIPT, cav)
    return {"groups": out}
