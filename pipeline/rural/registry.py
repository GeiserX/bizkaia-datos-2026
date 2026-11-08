"""Registro de explotaciones ganaderas (ODB), ejercicio 2021..2025: dairy-cattle records and heads,
beef contrast, Karrantza share, parcel-matched transitions of lost dairy records, the ejercicio-2023
recording change, dairy-sheep relabelling churn, and the egg-hen open question.

Unit of count: a de-duplicated FARM-RECORD (see DEDUP_KEY), not a farm ID: the file has no farm ID.
"""
from __future__ import annotations

from collections import Counter, defaultdict

import pandas as pd

from common import Numbers, check, check_manifest, code3, pct, read_semicolon_csv, strict_int, write_csv

SCRIPT = "pipeline/rural/registry.py"
DS = "ODB explotaciones-ganaderas (Registro de explotaciones ganaderas, resource {rid})"

HEADER = [
    "KODEA/CODIGO", "UDALERRIA/MUNICIPIO", "EKITALDIA/EJERCICIO", "USTIATEGI MOTA/TIPO EXPLOTACION",
    "ESPEZIE/ESPECIE", "AUTOKONTSUMO/AUTOCONSUMO", "EKOIZTEKO AHALMENA/CAPACIDAD PRODUCTIVA",
    "KALIFIKAZIO ZOOTEKNIKOA/CALIFICACION ZOOTECNICA", "JASANGARRITASUN/SOSTENIBILIDAD",
    "PRODUKZIO-SISTEMA/SISTEMA PRODUCTIVO", "GEHIENEZKO EDUKIERA BURU KOPURUA/CAP MAXIMA NUM CABEZAS",
    "HAZKUNTZA FORMA/FORMA CRIA", "ERROLDA/CENSO", "ERROLDA-DATA/FECHA CENSO", "POLIGONO/POLIGONO",
    "PARTZELA/PARCELA", "BARRUTIA/RECINTO",
]
COLS = ["codigo", "municipio", "ejercicio", "tipo", "especie", "autoconsumo", "capacidad", "calificacion",
        "sostenibilidad", "sistema", "cap_max", "forma_cria", "censo", "fecha_censo", "poligono", "parcela", "recinto"]
# One farm is repeated once per forma de cría and once per parcel, and every copy carries the farm's
# full census. A farm-record is one distinct value of this key. It drops: municipio name (same as
# codigo), cap_max and forma_cria (vary within a farm), and the three parcel fields.
DEDUP_KEY = ["codigo", "ejercicio", "tipo", "especie", "autoconsumo", "capacidad", "calificacion",
             "sostenibilidad", "sistema", "censo", "fecha_censo"]

LECHE = "Reproducción para producción de leche"
CARNE = "Reproducción para producción de carne"
BOV, OVI = "Bovidos", "Ovino"
YEARS = [2021, 2022, 2023, 2024, 2025]


def load(paths: dict[int, object]) -> pd.DataFrame:
    frames = []
    for year, path in sorted(paths.items()):
        check_manifest(path)
        where = f"registro ej{year} ({path.name})"
        rows = read_semicolon_csv(path, HEADER, where)
        df = pd.DataFrame(rows, columns=COLS).apply(lambda s: s.str.strip())
        ej = set(df["ejercicio"])
        check(ej == {str(year)}, f"{where}: EJERCICIO values {sorted(ej)}, expected only {year} "
              "(files are named by extraction date, one year after the ejercicio)")
        df["censo"] = [strict_int(v, f"{where} CENSO") for v in df["censo"]]
        df["codigo"] = df["codigo"].map(code3)
        df["year"] = year
        frames.append(df)
    df = pd.concat(frames, ignore_index=True)
    for y in YEARS:
        d = df[(df.year == y) & (df.especie == BOV)]
        check((d.calificacion == LECHE).sum() > 0 and (d.calificacion == CARNE).sum() > 0,
              f"ej{y}: dairy/beef label missing; the zootechnical labels changed")
    return df


def dedup(df: pd.DataFrame) -> pd.DataFrame:
    return df.drop_duplicates(subset=DEDUP_KEY + ["year"])


def karrantza_code(df: pd.DataFrame) -> str:
    codes = set(df.loc[df.municipio.str.upper().str.startswith("KARRANTZA"), "codigo"])
    check(len(codes) == 1, f"Karrantza must map to one INE code, got {codes}")
    return codes.pop()


def parcel_index(df: pd.DataFrame, year: int, especie: str) -> dict:
    """(codigo, poligono, parcela) -> {'labels': set, 'dairy_heads': max dairy censo}. Blank parcels skipped."""
    d = df[(df.year == year) & (df.especie == especie) & (df.poligono != "") & (df.parcela != "")
           & (df.parcela != "0")]
    idx: dict = defaultdict(lambda: {"labels": set(), "dairy_heads": 0, "heads": 0})
    for r in d.itertuples():
        e = idx[(r.codigo, r.poligono, r.parcela)]
        e["labels"].add(r.calificacion)
        e["heads"] = max(e["heads"], r.censo)
        if r.calificacion == LECHE:
            e["dairy_heads"] = max(e["dairy_heads"], r.censo)
    return idx


def relabel_class(labels: set) -> str:
    if CARNE in labels:
        return "reetiquetada_carne"
    if "Reproducción para producción mixta" in labels or "Mixta" in labels:
        return "reetiquetada_mixta"
    if "Recria de novillas" in labels:
        return "reetiquetada_recria"
    return "reetiquetada_otra"


def transitions(df: pd.DataFrame, a: int, b: int, especie: str) -> dict:
    ia, ib = parcel_index(df, a, especie), parcel_index(df, b, especie)
    da = {k: v for k, v in ia.items() if LECHE in v["labels"]}
    db = {k for k, v in ib.items() if LECHE in v["labels"]}
    lost = [k for k in da if k not in db]
    out = Counter()
    heads = Counter()
    for k in lost:
        cls = "sale_del_registro" if k not in ib else relabel_class(ib[k]["labels"])
        out[cls] += 1
        heads[cls] += da[k]["dairy_heads"]
    relab = sum(v for c, v in out.items() if c.startswith("reetiquetada"))
    return {"from": a, "to": b, "especie": especie, "dairy_keys_from": len(da), "dairy_keys_to": len(db),
            "lost": len(lost), "new": len(db - set(da)), "left_registry": out["sale_del_registro"],
            "left_registry_heads": heads["sale_del_registro"], "relabelled": relab,
            "relabelled_heads": sum(v for c, v in heads.items() if c.startswith("reetiquetada")),
            **{f"n_{c}": out[c] for c in ("reetiquetada_carne", "reetiquetada_mixta", "reetiquetada_recria", "reetiquetada_otra")}}


def run(paths: dict[int, object], rids: dict[int, str], N: Numbers) -> dict:
    df = load(paths)
    ds_all = [DS.format(rid=rids[y]) for y in YEARS]
    u = dedup(df)
    kc = karrantza_code(df)

    # ------------------------------------------------ yearly series
    series = []
    for y in YEARS:
        r, d = df[df.year == y], u[u.year == y]
        row = {"ejercicio": y, "rows_raw": len(r), "exact_duplicate_rows": int(r.duplicated(subset=COLS).sum()),
               "records_dedup": len(d)}
        for name, esp, cal in (("dairy_cattle", BOV, LECHE), ("beef_cattle", BOV, CARNE), ("all_cattle", BOV, None),
                               ("dairy_sheep", OVI, LECHE), ("meat_sheep", OVI, CARNE)):
            rr = r[(r.especie == esp) & ((r.calificacion == cal) if cal else True)]
            dd = d[(d.especie == esp) & ((d.calificacion == cal) if cal else True)]
            row[f"{name}_rows_raw"] = len(rr)
            row[f"{name}_records"] = len(dd)
            row[f"{name}_heads"] = int(dd.censo.sum())
            row[f"{name}_heads_raw"] = int(rr.censo.sum())
        dc = d[(d.especie == BOV) & (d.calificacion == LECHE)]
        row["dairy_cattle_records_karrantza"] = int((dc.codigo == kc).sum())
        row["dairy_cattle_heads_karrantza"] = int(dc[dc.codigo == kc].censo.sum())
        row["dairy_cattle_municipios"] = dc.codigo.nunique()
        row["dairy_cattle_median_heads"] = float(dc.censo.median())
        row["dairy_cattle_records_censo0"] = int((dc.censo == 0).sum())
        # sensitivity: key that also keeps the parcel fields (upper bound on farm-records)
        alt = r.drop_duplicates(subset=DEDUP_KEY + ["poligono", "parcela", "recinto"])
        row["dairy_cattle_records_alt_key_with_parcel"] = int(((alt.especie == BOV) & (alt.calificacion == LECHE)).sum())
        series.append(row)
    write_csv("registry_series.csv", series)
    S = {r["ejercicio"]: r for r in series}

    # Sanity: the dedup must never raise a count and must stay at or below the parcel-inclusive key.
    for r in series:
        check(r["dairy_cattle_records"] <= r["dairy_cattle_records_alt_key_with_parcel"] <= r["dairy_cattle_rows_raw"],
              f"dedup ordering broken in ej{r['ejercicio']}")

    a, b = S[2021], S[2025]
    dedup_def = ("Registros de explotación de bovino con calificación zootécnica «Reproducción para producción de "
                 "leche», tras quitar duplicados con la clave (código municipal, ejercicio, tipo, especie, "
                 "autoconsumo, capacidad, calificación, sostenibilidad, sistema, censo, fecha de censo).")
    cav_rec = ("El registro no publica identificador de explotación: contamos registros de explotación "
               "deduplicados, no explotaciones con NIF/REGA. Dos explotaciones distintas del mismo municipio con "
               "el mismo censo y la misma fecha de censo contarían como una.")
    for y in YEARS:
        N.add(f"rural.dairy_cattle_records.{y}", S[y]["dairy_cattle_records"], "registros",
              f"Explotaciones de vacuno de leche en Bizkaia, ejercicio {y}", dedup_def, ds_all, SCRIPT, cav_rec)
        N.add(f"rural.dairy_cattle_heads.{y}", S[y]["dairy_cattle_heads"], "cabezas",
              f"Cabezas de bovino en explotaciones de leche, ejercicio {y}",
              "Suma del campo CENSO de los registros de vacuno de leche deduplicados.", ds_all, SCRIPT,
              "CENSO es el censo bovino del registro (incluye recría y terneros), no solo vacas en ordeño. "
              + cav_rec)
        N.add(f"rural.dairy_cattle_rows_raw.{y}", S[y]["dairy_cattle_rows_raw"], "filas",
              f"Filas brutas de vacuno de leche en el fichero, ejercicio {y}",
              "Filas del CSV sin deduplicar (una explotación se repite por forma de cría y por parcela).",
              ds_all, SCRIPT, "Solo para documentar el efecto de la deduplicación; no citar como explotaciones.")
        N.add(f"rural.beef_cattle_records.{y}", S[y]["beef_cattle_records"], "registros",
              f"Explotaciones de vacuno de carne, ejercicio {y}",
              "Registros deduplicados de bovino con «Reproducción para producción de carne».", ds_all, SCRIPT, cav_rec)
        N.add(f"rural.beef_cattle_heads.{y}", S[y]["beef_cattle_heads"], "cabezas",
              f"Cabezas de bovino en explotaciones de carne, ejercicio {y}",
              "Suma de CENSO de los registros de vacuno de carne deduplicados.", ds_all, SCRIPT, cav_rec)
        N.add(f"rural.karrantza_dairy_records.{y}", S[y]["dairy_cattle_records_karrantza"], "registros",
              f"Explotaciones de vacuno de leche en Karrantza, ejercicio {y}",
              "Registros deduplicados de vacuno de leche con código municipal de Karrantza Harana/Valle de Carranza.",
              ds_all, SCRIPT, cav_rec)
        N.add(f"rural.dairy_cattle_municipios.{y}", S[y]["dairy_cattle_municipios"], "municipios",
              f"Municipios con al menos una explotación de vacuno de leche, ejercicio {y}",
              "Códigos municipales distintos entre los registros de vacuno de leche deduplicados.", ds_all, SCRIPT, "")
    N.add("rural.dairy_cattle_records.change_2021_2025_pct", pct(a["dairy_cattle_records"], b["dairy_cattle_records"]), "%",
          "Variación de explotaciones de vacuno de leche 2021-2025", "(2025 − 2021) / 2021 sobre registros deduplicados.",
          ds_all, SCRIPT, "Incluye el cambio de registro del ejercicio 2023 (ver rural.recording_change.*). " + cav_rec)
    N.add("rural.dairy_cattle_heads.change_2021_2025_pct", pct(a["dairy_cattle_heads"], b["dairy_cattle_heads"]), "%",
          "Variación de cabezas en explotaciones de leche 2021-2025", "(2025 − 2021) / 2021 sobre la suma de CENSO.",
          ds_all, SCRIPT, "CENSO incluye recría. " + cav_rec)
    N.add("rural.beef_cattle_records.change_2021_2025_pct", pct(a["beef_cattle_records"], b["beef_cattle_records"]), "%",
          "Variación de explotaciones de vacuno de carne 2021-2025", "(2025 − 2021) / 2021, registros deduplicados.",
          ds_all, SCRIPT, cav_rec)
    N.add("rural.beef_cattle_heads.change_2021_2025_pct", pct(a["beef_cattle_heads"], b["beef_cattle_heads"]), "%",
          "Variación de cabezas de vacuno de carne 2021-2025", "(2025 − 2021) / 2021, suma de CENSO deduplicada.",
          ds_all, SCRIPT, cav_rec)
    N.add("rural.all_cattle_records.change_2021_2025_pct", pct(a["all_cattle_records"], b["all_cattle_records"]), "%",
          "Variación de todos los registros de bovino 2021-2025", "(2025 − 2021) / 2021, registros deduplicados de bovino.",
          ds_all, SCRIPT, cav_rec)
    N.add("rural.all_cattle_heads.change_2021_2025_pct", pct(a["all_cattle_heads"], b["all_cattle_heads"]), "%",
          "Variación de cabezas de bovino 2021-2025", "(2025 − 2021) / 2021, suma de CENSO deduplicada de bovino.",
          ds_all, SCRIPT, cav_rec)
    for y in (2021, 2025):
        N.add(f"rural.all_cattle_heads.{y}", S[y]["all_cattle_heads"], "cabezas", f"Cabezas de bovino en Bizkaia, ejercicio {y}",
              "Suma de CENSO de todos los registros de bovino deduplicados.", ds_all, SCRIPT, cav_rec)
        N.add(f"rural.all_cattle_heads_raw.{y}", S[y]["all_cattle_heads_raw"], "cabezas",
              f"Cabezas de bovino sumando filas brutas, ejercicio {y}",
              "Suma de CENSO sin deduplicar: cuenta varias veces la misma explotación.", ds_all, SCRIPT,
              "Solo para mostrar el efecto de la trampa de duplicados. No citar como censo.")
        N.add(f"rural.dairy_cattle_median_heads.{y}", S[y]["dairy_cattle_median_heads"], "cabezas",
              f"Mediana de cabezas por explotación de leche, ejercicio {y}",
              "Mediana de CENSO entre registros de vacuno de leche deduplicados.", ds_all, SCRIPT, cav_rec)
        N.add(f"rural.karrantza_dairy_heads.{y}", S[y]["dairy_cattle_heads_karrantza"], "cabezas",
              f"Cabezas en explotaciones de leche de Karrantza, ejercicio {y}",
              "Suma de CENSO de los registros de vacuno de leche de Karrantza.", ds_all, SCRIPT, cav_rec)
        N.add(f"rural.karrantza_share_records.{y}", round(100 * S[y]["dairy_cattle_records_karrantza"] / S[y]["dairy_cattle_records"], 1), "%",
              f"Peso de Karrantza en las explotaciones de vacuno de leche, ejercicio {y}",
              "Registros de Karrantza / registros de Bizkaia, vacuno de leche deduplicado.", ds_all, SCRIPT, cav_rec)
        N.add(f"rural.karrantza_share_heads.{y}", round(100 * S[y]["dairy_cattle_heads_karrantza"] / S[y]["dairy_cattle_heads"], 1), "%",
              f"Peso de Karrantza en las cabezas de vacuno de leche, ejercicio {y}",
              "Cabezas de Karrantza / cabezas de Bizkaia, vacuno de leche deduplicado.", ds_all, SCRIPT, cav_rec)
        N.add(f"rural.dairy_cattle_records_censo0.{y}", S[y]["dairy_cattle_records_censo0"], "registros",
              f"Explotaciones de vacuno de leche con censo 0, ejercicio {y}",
              "Registros deduplicados de vacuno de leche con CENSO = 0 (siguen dados de alta sin animales).",
              ds_all, SCRIPT, "Están incluidos en el recuento de explotaciones de leche.")
        N.add(f"rural.dairy_cattle_records_alt_key.{y}", S[y]["dairy_cattle_records_alt_key_with_parcel"], "registros",
              f"Explotaciones de leche con la clave alternativa que conserva la parcela, ejercicio {y}",
              "Deduplicación que además conserva polígono, parcela y recinto (cota superior).", ds_all, SCRIPT,
              "Prueba de sensibilidad de la clave de deduplicación; no es la cifra principal.")

    # ------------------------------------------------ per municipio
    dc = u[(u.especie == BOV) & (u.calificacion == LECHE)]
    names = df.groupby("codigo").municipio.agg(lambda s: s.mode().iat[0])
    muni = []
    for code, g in dc.groupby("codigo"):
        row = {"codigo": code, "municipio": names[code]}
        for y in YEARS:
            gy = g[g.year == y]
            row[f"records_{y}"] = len(gy)
            row[f"heads_{y}"] = int(gy.censo.sum())
        muni.append(row)
    muni.sort(key=lambda r: (-r["records_2021"], r["municipio"]))
    write_csv("dairy_cattle_by_municipio.csv", muni)

    # ------------------------------------------------ transitions (parcel matching)
    trans = []
    for esp in (BOV, OVI):
        for a_, b_ in ((2023, 2024), (2024, 2025), (2023, 2025)):
            trans.append(transitions(df, a_, b_, esp))
    write_csv("dairy_transitions.csv", trans)
    T = {(t["especie"], t["from"], t["to"]): t for t in trans}
    tb = T[(BOV, 2023, 2025)]
    ts = T[(OVI, 2023, 2025)]
    ds_tr = [DS.format(rid=rids[y]) for y in (2023, 2025)]
    cav_tr = ("Emparejamiento por (municipio, polígono, parcela) entre los ejercicios 2023 y 2025; las filas sin parcela "
              "no se pueden emparejar. Una explotación que cambia de parcela aparece como pérdida y como alta nueva.")
    for k, lab in (("lost", "Parcelas de vacuno de leche de 2023 que ya no son de leche en 2025"),
                   ("left_registry", "…de ellas, parcelas que desaparecen del registro bovino"),
                   ("left_registry_heads", "Cabezas de leche (2023) en parcelas que desaparecen del registro"),
                   ("relabelled", "…de ellas, parcelas que siguen con bovino reetiquetado (carne, mixta, recría)"),
                   ("relabelled_heads", "Cabezas de leche (2023) en parcelas reetiquetadas"),
                   ("n_reetiquetada_carne", "…reetiquetadas como carne"),
                   ("new", "Parcelas de vacuno de leche nuevas en 2025 (no lo eran en 2023)"),
                   ("dairy_keys_from", "Parcelas con vacuno de leche en 2023"),
                   ("dairy_keys_to", "Parcelas con vacuno de leche en 2025")):
        N.add(f"rural.transition_cattle_2023_2025.{k}", int(tb[k]), "parcelas" if "heads" not in k else "cabezas",
              lab, "Claves (municipio, polígono, parcela) de bovino con calificación de leche; ver dairy_transitions.csv.",
              ds_tr, SCRIPT, cav_tr + " Escribir «dejan la leche», no «cierran».")
    for k, lab in (("lost", "Parcelas de ovino de leche de 2023 que ya no son de leche en 2025"),
                   ("relabelled", "…de ellas, parcelas que siguen con ovino reetiquetado"),
                   ("n_reetiquetada_carne", "…reetiquetadas como carne"),
                   ("relabelled_heads", "Cabezas de ovino de leche (2023) en parcelas reetiquetadas"),
                   ("left_registry", "…de ellas, parcelas que desaparecen del registro ovino"),
                   ("new", "Parcelas de ovino de leche nuevas en 2025")):
        N.add(f"rural.transition_sheep_2023_2025.{k}", int(ts[k]), "parcelas" if "heads" not in k else "cabezas", lab,
              "Claves (municipio, polígono, parcela) de ovino con calificación de leche; ver dairy_transitions.csv.",
              ds_tr, SCRIPT, cav_tr + " Ovino de leche: solo como rotación de etiquetas. PROHIBIDO hablar de cierres.")

    # ------------------------------------------------ ejercicio-2023 recording change
    rc = []
    for y in YEARS:
        r = df[df.year == y]
        dairy = r[(r.especie == BOV) & (r.calificacion == LECHE)]
        bov = r[r.especie == BOV]
        rc.append({"ejercicio": y, "dairy_cattle_rows": len(dairy),
                   "dairy_cattle_rows_blank_parcel": int(((dairy.parcela == "") | (dairy.parcela == "0")).sum()),
                   "dairy_rows_cattle_or_sheep": int(((r.especie.isin([BOV, OVI])) & (r.calificacion == LECHE)).sum()),
                   "dairy_rows_cattle_or_sheep_blank_parcel": int(((r.especie.isin([BOV, OVI])) & (r.calificacion == LECHE)
                                                                   & ((r.parcela == "") | (r.parcela == "0"))).sum()),
                   "cattle_rows": len(bov), "cattle_rows_with_capacidad": int((bov.capacidad != "").sum()),
                   "cattle_rows_with_sistema": int((bov.sistema != "").sum())})
    write_csv("recording_change.csv", rc)
    R = {r["ejercicio"]: r for r in rc}
    check(R[2022]["cattle_rows_with_capacidad"] == 0 and R[2023]["cattle_rows_with_capacidad"] > 0,
          "expected the bovine capacidad field to appear first in ejercicio 2023")
    for y in (2022, 2023):
        N.add(f"rural.recording_change.dairy_rows_blank_parcel.{y}", R[y]["dairy_rows_cattle_or_sheep_blank_parcel"], "filas",
              f"Filas de leche (bovino y ovino) sin parcela, ejercicio {y}", "Filas brutas con PARCELA vacía o 0.",
              [DS.format(rid=rids[y])], SCRIPT, "Cambio de registro en el ejercicio 2023; va en el recuadro de método.")
        N.add(f"rural.recording_change.dairy_rows.{y}", R[y]["dairy_rows_cattle_or_sheep"], "filas",
              f"Filas de leche (bovino y ovino), ejercicio {y}", "Filas brutas con calificación de leche.",
              [DS.format(rid=rids[y])], SCRIPT, "")
        N.add(f"rural.recording_change.cattle_rows_with_capacidad.{y}", R[y]["cattle_rows_with_capacidad"], "filas",
              f"Filas de bovino con el campo capacidad (Grupo I/II/III), ejercicio {y}",
              "Filas brutas de bovino con CAPACIDAD PRODUCTIVA no vacía.", [DS.format(rid=rids[y])], SCRIPT,
              "El campo aparece por primera vez en el fichero del ejercicio 2023.")

    # ------------------------------------------------ dairy sheep: relabelling churn only
    for y in YEARS:
        N.add(f"rural.dairy_sheep_records.{y}", S[y]["dairy_sheep_records"], "registros",
              f"Registros de ovino de leche, ejercicio {y}", "Registros deduplicados de ovino con calificación de leche.",
              ds_all, SCRIPT, "PROHIBIDO presentarlo como cierres: la caída es sobre todo reetiquetado a carne "
              "(ver rural.transition_sheep_2023_2025.*).")
    N.add("rural.meat_sheep_records.2021", S[2021]["meat_sheep_records"], "registros", "Registros de ovino de carne, ejercicio 2021",
          "Registros deduplicados de ovino con calificación de carne.", ds_all, SCRIPT, cav_rec)
    N.add("rural.meat_sheep_records.2025", S[2025]["meat_sheep_records"], "registros", "Registros de ovino de carne, ejercicio 2025",
          "Registros deduplicados de ovino con calificación de carne.", ds_all, SCRIPT, cav_rec)

    # ------------------------------------------------ hens: open question only
    hens = []
    for y in YEARS:
        h = u[(u.year == y) & (u.especie == "Gallinas") & u.calificacion.str.contains("huevos", case=False)]
        hens.append({"ejercicio": y, "egg_hen_records": len(h), "egg_hen_heads": int(h.censo.sum()),
                     "egg_hen_records_autoconsumo": int((h.autoconsumo == "S").sum())})
    write_csv("open_question_hens.csv", hens)
    for y in (2021, 2025):
        hy = next(x for x in hens if x["ejercicio"] == y)
        N.add(f"rural.OPEN_QUESTION.egg_hens_heads.{y}", hy["egg_hen_heads"], "gallinas",
              f"[PREGUNTA ABIERTA] Gallinas en explotaciones de huevos, ejercicio {y}",
              "Suma de CENSO de registros deduplicados de gallinas con calificación de huevos.", ds_all, SCRIPT,
              "NO es un hallazgo. Las dos granjas grandes aparecen casi vacías en 2025; puede ser un censo con naves "
              "vacías. Causa sin verificar. PROHIBIDO usarlo como hallazgo.")
    return {"series": series, "transitions": trans, "recording_change": rc, "karrantza_code": kc}
