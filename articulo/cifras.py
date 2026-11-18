"""Cifras propias del artículo (entrega c) que no están en data/derived/rural/numbers.json.

Son de dos tipos:
- comparaciones calculadas solo a partir de entradas de numbers.json (variaciones 2023-2025, diferencias);
- comprobaciones del emparejamiento por parcela, calculadas desde el registro bruto con el mismo
  lector y la misma clave que pipeline/rural/registry.py (se importa, no se copia).

Escribe articulo/numbers.json con el mismo formato que el pipeline: {id, value, unit, label_es,
definition, datasets, script, caveat}. Los ids empiezan por «art.». build.py y charts.py leen los dos ficheros.

    uv run python articulo/cifras.py     # después de pipeline/rural/run.py
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline" / "rural"))

import births  # noqa: E402
import download  # noqa: E402
import registry as R  # noqa: E402

DER = ROOT / "data" / "derived" / "rural"
SCRIPT = "articulo/cifras.py"
N = {e["id"]: e for e in json.loads((DER / "numbers.json").read_text())}
OUT: list[dict] = []


def check(cond: bool, msg: str) -> None:
    if not cond:
        raise SystemExit(f"cifras.py: {msg}")


def v(i: str):
    return N[i]["value"]


def add(id_, value, unit, label, definition, sources: list[str], caveat=""):
    """sources: ids de numbers.json de los que sale la cifra, o «registro bruto»."""
    ds = sorted({d for s in sources if s in N for d in N[s]["datasets"]})
    if "registro bruto" in sources:
        ds += [R.DS.format(rid=download.REGISTRY[y][0]) for y in (2023, 2024, 2025)]
    check(ds, f"{id_}: sin procedencia")
    OUT.append({"id": id_, "value": value, "unit": unit, "label_es": label,
                "definition": definition + (f" Sale de: {', '.join(s for s in sources if s in N)}." if any(s in N for s in sources) else ""),
                "datasets": ds, "script": SCRIPT, "caveat": caveat})


def pct(a, b):
    return round((b - a) / a * 100, 1)


def comparisons() -> None:
    for kind, unit in (("records", "registros"), ("heads", "cabezas")):
        a, b = f"rural.dairy_cattle_{kind}.2023", f"rural.dairy_cattle_{kind}.2025"
        add(f"art.dairy_cattle_{kind}.change_2023_2025_pct", pct(v(a), v(b)), "%",
            f"Variación de {unit} de vacuno de leche del registro, ejercicio 2023 a 2025",
            "(2025 − 2023) / 2023 × 100, un decimal.", [a, b])
    a, b = "rural.ext.gv_milk_total_thousand_l.2023", "rural.ext.gv_milk_total_thousand_l.2025"
    add("art.ext.gv_milk_total.change_2023_2025_pct", pct(v(a), v(b)), "%",
        "Variación de la leche de vaca producida en Bizkaia (Gobierno Vasco), 2023 a 2025",
        "(2025 − 2023) / 2023 × 100, un decimal. Fuente externa (complemento).", [a, b])
    for kind in ("beef", "dairy"):
        a, b = f"rural.{kind}_cattle_records.2021", f"rural.{kind}_cattle_records.2025"
        add(f"art.{kind}_cattle_records.lost_2021_2025", v(a) - v(b), "registros",
            f"Registros de vacuno de {'carne' if kind == 'beef' else 'leche'} perdidos entre 2021 y 2025",
            "Registros 2021 − registros 2025 (saldo neto).", [a, b])
    for a_, b_ in (("2021", "2025"),):
        k, t = f"rural.karrantza_dairy_records.{b_}", f"rural.dairy_cattle_records.{b_}"
        add("art.dairy_cattle_records_outside_karrantza.2025", v(t) - v(k), "registros",
            "Explotaciones de vacuno de leche fuera de Karrantza, ejercicio 2025", "Total − Karrantza.", [t, k])
        k, t = f"rural.karrantza_dairy_heads.{b_}", f"rural.dairy_cattle_heads.{b_}"
        add("art.dairy_cattle_heads_outside_karrantza.2025", v(t) - v(k), "cabezas",
            "Cabezas en explotaciones de leche fuera de Karrantza, ejercicio 2025", "Total − Karrantza.", [t, k])
        s = "rural.karrantza_share_heads.2025"
        add("art.dairy_cattle_heads_outside_karrantza_share.2025", round(100 - v(s), 1), "%",
            "Peso de las cabezas de leche fuera de Karrantza, ejercicio 2025", "100 − peso de Karrantza.", [s])
    s = "rural.dairy_sheep_records"
    add("art.dairy_sheep_records.lost_2022_2023", v(f"{s}.2022") - v(f"{s}.2023"), "registros",
        "Registros de ovino de leche perdidos del ejercicio 2022 al 2023", "2022 − 2023.", [f"{s}.2022", f"{s}.2023"])
    add("art.dairy_sheep_records.lost_2021_2025", v(f"{s}.2021") - v(f"{s}.2025"), "registros",
        "Registros de ovino de leche perdidos entre 2021 y 2025", "2021 − 2025.", [f"{s}.2021", f"{s}.2025"])
    f = "rural.births.cohort2023_fate_2025"
    add("art.births.cohort2023_fate_2025.below_threshold", v(f"{f}.fewer_frisona") + v(f"{f}.calves_no_frisona") + v(f"{f}.no_calves"),
        "explotaciones REGA", "Explotaciones lecheras de 2023 (10 o más terneros Frisona) que en 2025 quedan por debajo del umbral",
        "Suma de fewer_frisona, calves_no_frisona y no_calves.", [f"{f}.fewer_frisona", f"{f}.calves_no_frisona", f"{f}.no_calves"])
    add("art.births.cohort2023_fate_2025.still_calving", v(f"{f}.fewer_frisona") + v(f"{f}.calves_no_frisona"),
        "explotaciones REGA", "…de ellas, explotaciones que siguen registrando nacimientos de bovino en 2025",
        "fewer_frisona + calves_no_frisona.", [f"{f}.fewer_frisona", f"{f}.calves_no_frisona"])
    k, t = "rural.births.frisona_karrantza.2025", "rural.births.frisona_calves.2025"
    add("art.births.frisona_karrantza_share.2025", round(v(k) / v(t) * 100, 1), "%",
        "Peso de Karrantza en los terneros Frisona nacidos en Bizkaia, 2025", "Karrantza / total × 100.", [k, t])
    add("art.births.dairy_proxy_threshold", births.MIN_FRISONA, "terneros Frisona",
        "Umbral del indicador lechero: 10 o más terneros Frisona nacidos en el año en una explotación REGA",
        "MIN_FRISONA de pipeline/rural/births.py, umbral de rural.births.dairy_proxy_farms.", ["rural.births.dairy_proxy_farms.2023"])
    a, b = "rural.dairy_cattle_records.2022", "rural.dairy_cattle_records.2023"
    add("art.dairy_cattle_records.drop_2022_2023", v(a) - v(b), "registros",
        "Registros de vacuno de leche menos del ejercicio 2022 al 2023 (el fichero del cambio de registro)", "2022 − 2023.", [a, b])
    a, b = "rural.births.frisona_calves.2023", "rural.births.frisona_calves.2025"
    add("art.births.frisona_calves.drop_2023_2025", v(a) - v(b), "terneros",
        "Terneros Frisona menos en Bizkaia, 2025 frente a 2023", "2023 − 2025.", [a, b])
    a, b = "rural.births.cohort2023_mestizo_share.2023", "rural.births.cohort2023_mestizo_share.2025"
    add("art.births.cohort2023_mestizo_share.change_pts", round(v(b) - v(a), 1), "puntos",
        "Subida de la cuota de terneros cruzados en las explotaciones lecheras de 2023, de 2023 a 2025", "2025 − 2023.", [a, b])
    with open(DER / "births_summary.csv") as fh:
        bs = {r["ejercicio"]: r for r in csv.DictReader(fh)}
    calves23, calves25 = int(bs["2023"]["cohort2023_calves"]), int(bs["2025"]["cohort2023_calves"])
    # Terneros cruzados en números absolutos: cuota × terneros de esas mismas explotaciones, cada año.
    # Las cuotas vienen redondeadas a un decimal; el intervalo cubre ese redondeo.
    mest = lambda share, n: share / 100 * n  # noqa: E731
    extra = mest(v(b), calves25) - mest(v(a), calves23)
    lo = mest(v(b) - 0.05, calves25) - mest(v(a) + 0.05, calves23)
    hi = mest(v(b) + 0.05, calves25) - mest(v(a) - 0.05, calves23)
    check(25 <= lo and hi <= 40, f"terneros cruzados de más fuera de «unos 30»: {lo:.0f} a {hi:.0f}")
    add("art.births.cohort2023_mestizo_calves.change_2023_2025_approx", int(round(extra, -1)), "terneros",
        "Terneros cruzados de más en las explotaciones lecheras de 2023, de 2023 a 2025 (número absoluto, aproximado)",
        f"cuota 2025 × terneros 2025 ({calves25}) − cuota 2023 × terneros 2023 ({calves23}), de births_summary.csv, "
        f"= {extra:.0f} ({lo:.0f} a {hi:.0f} con el redondeo de las cuotas), redondeado a la decena.", [a, b],
        "Aproximación: las cuotas publicadas llevan un decimal.")


def parcel_checks() -> None:
    paths = {y: next((ROOT / "data/raw/rural/registro").glob(f"registro_ej{y}_*.csv")) for y in R.YEARS}
    df = R.load(paths)
    blank = (df.poligono == "") | (df.parcela == "") | (df.parcela == "0")
    u = R.dedup(df)
    for esp, tag, nid in ((R.BOV, "cattle", "rural.transition_cattle_2023_2025"), (R.OVI, "sheep", "rural.transition_sheep_2023_2025")):
        ia, ib = R.parcel_index(df, 2023, esp), R.parcel_index(df, 2025, esp)
        da = {k for k, e in ia.items() if R.LECHE in e["labels"]}
        db = {k for k, e in ib.items() if R.LECHE in e["labels"]}
        new = db - da
        check(len(new) == v(f"{nid}.new"), f"{tag}: altas {len(new)} ≠ numbers.json {v(nid + '.new')}")
        d23 = df[(df.year == 2023) & (df.especie == esp) & (df.calificacion == R.LECHE)]
        blank_munis = set(d23[blank[d23.index]].codigo)
        n_art = sum(1 for k in new if k[0] in blank_munis)
        add(f"art.transition_{tag}_2023_2025.new_in_blank_parcel_municipio", n_art, "parcelas",
            f"Altas de parcela lechera 2023→2025 ({'bovino' if tag == 'cattle' else 'ovino'}) en municipios que en 2023 tenían filas de leche sin parcela",
            "Claves (municipio, polígono, parcela) de leche en 2025 que no lo eran en 2023, cuyo municipio tenía en 2023 "
            "al menos una fila de leche de la misma especie sin parcela.", ["registro bruto", f"{nid}.new"],
            "Son, sobre todo, explotaciones que ya existían y a las que se rellenó la parcela después de 2023.")
        if esp != R.BOV:
            continue
        # filas de leche sin parcela en 2023: registros deduplicados, y cuáles dejan de ser de leche en 2024 y 2025
        rec23 = u[(u.year == 2023) & (u.especie == esp) & (u.calificacion == R.LECHE)]
        rows_blank = d23[blank[d23.index]]
        recs_blank = rec23.merge(rows_blank[R.DEDUP_KEY + ["year"]].drop_duplicates(), on=R.DEDUP_KEY + ["year"])
        add("art.cattle_dairy_records_blank_parcel.2023", len(recs_blank), "registros",
            "Registros de vacuno de leche de 2023 con fila sin parcela (no emparejables)",
            "Registros deduplicados con alguna fila de leche sin polígono o parcela.", ["registro bruto"])
        muskiz = recs_blank[recs_blank.codigo == "071"]
        check(len(muskiz) == 3 and set(muskiz.municipio.str.upper()) == {"MUSKIZ"},
              f"se esperaban 3 registros sin parcela en Muskiz (071), hay {len(muskiz)}; revisa el texto")
        add("art.cattle_dairy_records_blank_parcel_muskiz.2023", len(muskiz), "registros",
            "…de ellos, registros de vacuno de leche sin parcela en 2023 en Muskiz",
            "Registros sin parcela en 2023 cuyo código de municipio es 071 (Muskiz).", ["registro bruto"],
            "Muskiz sigue con explotaciones de leche en 2025 (art.dairy_cattle_records_muskiz.2025).")
        later = u[(u.year == 2025) & (u.especie == esp) & (u.calificacion == R.LECHE)]
        gone = recs_blank[~recs_blank.codigo.isin(set(later.codigo))]
        add("art.cattle_dairy_records_blank_parcel_left_dairy.2025", len(gone), "registros",
            "…de ellos, registros de municipios sin ninguna explotación de leche en 2025 (destino desconocido): "
            + ", ".join(sorted(gone.municipio.str.title())),
            "Registros sin parcela en 2023 cuyo municipio ya no tiene vacuno de leche en 2025.", ["registro bruto"],
            "No se pueden emparejar: no se sabe si salen del registro o se reetiquetan.")
        rel = v(f"{nid}.relabelled")
        add("art.transition_cattle_2023_2025.lost_incl_blank_exits", v(f"{nid}.lost") + len(gone), "parcelas o registros",
            "Pérdidas de leche 2023→2025 si se suman las 2 salidas sin parcela", "lost + registros sin parcela que dejan la leche.",
            [f"{nid}.lost", "registro bruto"], "Cota prudente: cuenta como salidas del registro las dos de destino desconocido.")
        # la parcela reetiquetada a mixta: cabezas
        mix = [k for k in da - db if k in ib and R.relabel_class(ib[k]["labels"]) == "reetiquetada_mixta"]
        rec = [k for k in da - db if k in ib and R.relabel_class(ib[k]["labels"]) == "reetiquetada_recria"]
        for nm, lst in (("n_mixta", mix), ("n_recria", rec)):
            add(f"art.transition_cattle_2023_2025.{nm}", len(lst), "parcelas",
                f"Parcelas de leche 2023 reetiquetadas en 2025 como {'producción mixta' if nm == 'n_mixta' else 'recría de novillas'}",
                "Clasificación de pipeline/rural/registry.py (relabel_class).", ["registro bruto", f"{nid}.relabelled"])
        check(len(mix) == 1, f"se esperaba 1 parcela reetiquetada a mixta, hay {len(mix)}")
        add("art.transition_cattle_2023_2025.relabelled_mixta_heads", ia[mix[0]]["dairy_heads"], "cabezas",
            "Cabezas de leche (2023) de la parcela que pasa a producción mixta", "Censo de leche 2023 de esa parcela.",
            ["registro bruto", f"{nid}.relabelled_heads"], "Una explotación mixta puede seguir ordeñando.")
        check(rel == 7, "relabelled cambió; revisa el texto")


def municipios_2025() -> None:
    with open(DER / "dairy_cattle_by_municipio.csv") as fh:
        rows = list(csv.DictReader(fh))
    src = "rural.dairy_cattle_municipios.2025"
    on = [r for r in rows if int(r["records_2025"]) > 0]
    check(len(on) == v(src), "municipios 2025 no cuadra con numbers.json")
    add("art.dairy_cattle_municipios_outside_karrantza.2025", len(on) - 1, "municipios",
        "Municipios con vacuno de leche fuera de Karrantza, ejercicio 2025", "Municipios con registros − 1.", [src])
    names = {"071": "muskiz", "032": "elorrio", "079": "errigoiti", "037": "galdames", "040": "gatika"}
    for r in on:
        if r["codigo"] in names:
            add(f"art.dairy_cattle_records_{names[r['codigo']]}.2025", int(r["records_2025"]), "registros",
                f"Explotaciones de vacuno de leche en {r['municipio'].title()}, ejercicio 2025",
                "dairy_cattle_by_municipio.csv, records_2025.", [src])
            add(f"art.dairy_cattle_heads_{names[r['codigo']]}.2025", int(r["heads_2025"]), "cabezas",
                f"Cabezas en explotaciones de leche en {r['municipio'].title()}, ejercicio 2025",
                "dairy_cattle_by_municipio.csv, heads_2025.", [src])
    others = [r for r in on if r["codigo"] not in names and not r["municipio"].startswith("KARRANTZA")]
    check(all(int(r["records_2025"]) == 1 for r in others), "fuera de los nombrados, algún municipio tiene más de 1 registro")
    add("art.dairy_cattle_municipios_with_one_record.2025", len(others) + 1, "municipios",
        "Municipios con un solo registro de vacuno de leche en 2025", "Cuenta de municipios con records_2025 = 1.", [src])


def main() -> None:
    comparisons()
    parcel_checks()
    municipios_2025()
    ids = [x["id"] for x in OUT]
    check(len(ids) == len(set(ids)), "ids repetidos")
    check(not set(ids) & set(N), "un id de cifras.py ya existe en numbers.json")
    (ROOT / "articulo" / "numbers.json").write_text(json.dumps(OUT, ensure_ascii=False, indent=1) + "\n")
    for x in OUT:
        print(f"{x['id']} = {x['value']} {x['unit']}")


if __name__ == "__main__":
    main()
