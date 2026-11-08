"""Gráficos del artículo «Bizkaia se queda sin leche».

Lee solo data/derived/rural/ (CSV del pipeline y numbers.json). Las series se dibujan desde los CSV;
toda cifra escrita sobre un gráfico sale de numbers.json por su id. Cada gráfico se genera dos veces:
oscuro (web) y claro (impresión).

    uv run python articulo/charts.py
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DER = ROOT / "data" / "derived" / "rural"
OUT = ROOT / "articulo" / "fig"
N = {e["id"]: e for e in json.loads((DER / "numbers.json").read_text())}
USED: set[str] = set()


def n(i: str):
    USED.add(i)
    return N[i]["value"]


def es(v, dec=None) -> str:
    """Formato español: punto de millares, coma decimal."""
    if dec is None:
        dec = 0 if float(v).is_integer() else 1
    s = f"{abs(v):,.{dec}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    if dec == 0 and abs(v) < 10000 and abs(v) >= 1000:
        pass  # 4 cifras también con punto, como en el texto
    return ("−" if v < 0 else "") + s


def pct(i: str) -> str:
    v = n(i)
    return ("+" if v > 0 else "−" if v < 0 else "") + es(abs(v), 1) + " %"


THEMES = {
    "dark": dict(bg="#1a1a19", fg="#f0efec", fg2="#c3c2b7", grid="#3a3a37",
                 milk="#3987e5", beef="#d95926", pasture="#199e70", ctx="#8a8983", violet="#9085e9"),
    "light": dict(bg="#ffffff", fg="#0b0b0b", fg2="#52514e", grid="#dcdbd6",
                  milk="#2a78d6", beef="#eb6834", pasture="#13855c", ctx="#8a8983", violet="#6250d6"),
}
YEARS = [2021, 2022, 2023, 2024, 2025]


def base(t, w=8.0, h=4.6):
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10.5})
    fig, ax = plt.subplots(figsize=(w, h), dpi=200)
    fig.patch.set_facecolor(t["bg"])
    ax.set_facecolor(t["bg"])
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(t["fg2"])
    ax.tick_params(colors=t["fg2"], length=0)
    ax.yaxis.grid(True, color=t["grid"], linewidth=0.8)
    ax.set_axisbelow(True)
    return fig, ax


def titles(fig, t, title, sub, source):
    fig.text(0.02, 0.965, title, color=t["fg"], fontsize=14, fontweight="bold", va="top")
    fig.text(0.02, 0.895, sub, color=t["fg2"], fontsize=10.5, va="top")
    fig.text(0.02, 0.02, source, color=t["fg2"], fontsize=8.5, va="bottom")


def save(fig, name, theme):
    fig.savefig(OUT / f"{name}-{theme}.png", facecolor=fig.get_facecolor())
    plt.close(fig)


SRC_REG = "Fuente: Open Data Bizkaia, Registro de explotaciones ganaderas (ejercicios 2021-2025), registros deduplicados."


def g1_indice(t, theme):
    """La leche cae, lo demás aguanta: índice 2021 = 100."""
    reg = pd.read_csv(DER / "registry_series.csv").set_index("ejercicio")
    sup = pd.read_csv(DER / "superficies_groups.csv").set_index("ejercicio")
    series = [
        ("Explotaciones de leche", reg["dairy_cattle_records"], t["milk"], "-", pct("rural.dairy_cattle_records.change_2021_2025_pct")),
        ("Cabezas (leche)", reg["dairy_cattle_heads"], t["milk"], "--", pct("rural.dairy_cattle_heads.change_2021_2025_pct")),
        ("Explotaciones de carne", reg["beef_cattle_records"], t["beef"], "-", pct("rural.beef_cattle_records.change_2021_2025_pct")),
        ("Cabezas (carne)", reg["beef_cattle_heads"], t["beef"], "--", pct("rural.beef_cattle_heads.change_2021_2025_pct")),
        ("Pasto declarado (ha)", sup["pasto"], t["pasture"], "-", pct("rural.pasture_ha.change_2021_2025_pct")),
    ]
    fig, ax = base(t, w=9.0, h=5.0)
    fig.subplots_adjust(left=0.07, right=0.62, top=0.80, bottom=0.17)
    ends = []
    for label, s, c, ls, endtxt in series:
        idx = s.loc[YEARS] / s.loc[2021] * 100
        ax.plot(YEARS, idx.values, color=c, lw=2.2, ls=ls, marker="o", ms=4.5,
                markeredgecolor=t["bg"], markeredgewidth=1.2)
        ends.append([idx.loc[2025], f"{label}  {endtxt}", c])
    # separa etiquetas que se pisan
    ends.sort(key=lambda e: e[0])
    for i in range(1, len(ends)):
        if ends[i][0] - ends[i - 1][0] < 2.6:
            ends[i][0] = ends[i - 1][0] + 2.6
    for y, txt, c in ends:
        ax.annotate(txt, xy=(2025.12, y), xycoords="data", color=t["fg"], fontsize=9.5, va="center",
                    annotation_clip=False)
        ax.plot([2025.02, 2025.1], [y, y], color=c, lw=2.2, clip_on=False)
    ax.axhline(100, color=t["fg2"], lw=0.8)
    ax.set_xticks(YEARS)
    ax.set_ylim(80, 108)
    ax.set_xlim(2020.8, 2025.1)
    ax.set_ylabel("índice, ejercicio 2021 = 100", color=t["fg2"])
    titles(fig, t, "La leche cae; la carne y el pasto aguantan",
           "Evolución de cada serie respecto a 2021 (=100). Variación 2021-2025 al final de cada línea.",
           SRC_REG + "\nPasto: Declaración anual de superficies (con cambios de etiquetas en 2023 y 2025).")
    save(fig, "g1-indice", theme)


def g2_karrantza(t, theme):
    reg = pd.read_csv(DER / "registry_series.csv").set_index("ejercicio")
    k = reg.loc[YEARS, "dairy_cattle_records_karrantza"]
    tot = reg.loc[YEARS, "dairy_cattle_records"]
    rest = tot - k
    fig, ax = base(t)
    fig.subplots_adjust(left=0.07, right=0.97, top=0.76, bottom=0.12)
    ax.bar(YEARS, k, color=t["milk"], width=0.62, label="Karrantza", edgecolor=t["bg"], linewidth=2)
    ax.bar(YEARS, rest, bottom=k, color=t["ctx"], width=0.62, label="Resto de Bizkaia",
           edgecolor=t["bg"], linewidth=2)
    for y in YEARS:
        ax.text(y, n(f"rural.dairy_cattle_records.{y}") + 1.5, es(n(f"rural.dairy_cattle_records.{y}")),
                ha="center", color=t["fg"], fontsize=10.5, fontweight="bold")
        ax.text(y, n(f"rural.karrantza_dairy_records.{y}") / 2, es(n(f"rural.karrantza_dairy_records.{y}")),
                ha="center", va="center", color="#ffffff", fontsize=10)
    ax.set_xticks(YEARS)
    ax.set_ylim(0, 92)
    ax.legend(loc="upper right", frameon=False, labelcolor=t["fg"], ncol=2)
    titles(fig, t, "Lo que queda de leche está en Karrantza",
           f"Explotaciones de vacuno de leche por ejercicio.\nEn 2025 el valle reúne el "
           f"{es(n('rural.karrantza_share_records.2025'), 1)} % de los registros y el "
           f"{es(n('rural.karrantza_share_heads.2025'), 1)} % de las cabezas.",
           SRC_REG)
    save(fig, "g2-karrantza", theme)


def g3_leche(t, theme):
    gv = pd.read_csv(DER / "external_gv_milk_bizkaia.csv")
    fig, ax = base(t)
    fig.subplots_adjust(left=0.08, right=0.97, top=0.80, bottom=0.15)
    ys = gv["year"].tolist()
    vals = (gv["bizkaia_total_milk_thousand_l"] / 1000).tolist()
    ax.bar(ys, vals, color=[t["milk"] if y >= 2021 else t["ctx"] for y in ys], width=0.7,
           edgecolor=t["bg"], linewidth=1.5)
    ax.axvline(2014.5, color=t["fg2"], lw=1, ls=":")
    ax.text(2014.35, 71, "31 de marzo de 2015:\nfin de las cuotas lácteas", color=t["fg2"], fontsize=9, ha="right", va="top")
    for y in (2009, 2021, 2025):
        v = n(f"rural.ext.gv_milk_total_thousand_l.{y}") / 1000
        ax.text(y, v + 1.2, es(round(v, 1), 1), ha="center", color=t["fg"], fontsize=10, fontweight="bold")
    ax.set_ylim(0, 74)
    ax.set_xticks([2009, 2011, 2013, 2015, 2017, 2019, 2021, 2023, 2025])
    ax.set_ylabel("millones de litros", color=t["fg2"])
    titles(fig, t, "Desde 2021, cada año sale menos leche",
           f"Leche de vaca producida en Bizkaia, millones de litros. "
           f"{pct('rural.ext.gv_milk_total.change_2021_2025_pct')} desde 2021 y "
           f"{pct('rural.ext.gv_milk_total.change_2009_2025_pct')} desde 2009.",
           "Fuente externa (complemento): Gobierno Vasco, «Producción y destino de la leche de ganado bovino de la C.A. de Euskadi».")
    save(fig, "g3-leche", theme)


def g4_censo(t, theme):
    c = pd.read_csv(DER / "external_censo_agrario_bizkaia.csv")
    fig, ax = base(t)
    fig.subplots_adjust(left=0.08, right=0.97, top=0.80, bottom=0.20)
    xs = range(len(c))
    ax.bar(xs, c["bizkaia_holdings_with_dairy_cows"], color=t["ctx"], width=0.55, edgecolor=t["bg"], linewidth=2)
    ax.bar([3], [c["bizkaia_holdings_with_dairy_cows"].iloc[3]], color=t["milk"], width=0.55)
    for i, y in enumerate(c["year"]):
        v = n(f"rural.ext.censo_dairy_holdings.{y}")
        ax.text(i, v + 120, es(v), ha="center", color=t["fg"], fontsize=11, fontweight="bold")
    ax.set_xticks(list(xs))
    ax.set_xticklabels([f"{y}\n({s.split()[0]})" for y, s in zip(c["year"], c["source"])], color=t["fg2"])
    ax.set_ylim(0, 6600)
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: es(v)))
    titles(fig, t, "Una caída que viene de lejos",
           "Explotaciones con vacas lecheras en Bizkaia según cada Censo Agrario.",
           "Fuentes externas (complemento): Eustat, Censo Agrario 1989, 1999 y 2009; INE, Censo Agrario 2020.\nMétodos y umbrales pueden diferir entre censos.")
    save(fig, "g4-censo", theme)


def g5_destino(t, theme):
    """Qué fue de las parcelas lecheras perdidas entre 2023 y 2025."""
    fig, ax = base(t, h=4.2)
    ax.yaxis.grid(False)
    ax.xaxis.grid(True, color=t["grid"], linewidth=0.8)
    fig.subplots_adjust(left=0.22, right=0.95, top=0.70, bottom=0.17)
    rows = [
        ("Ovino de leche", n("rural.transition_sheep_2023_2025.relabelled"), n("rural.transition_sheep_2023_2025.left_registry")),
        ("Vacuno de leche", n("rural.transition_cattle_2023_2025.relabelled"), n("rural.transition_cattle_2023_2025.left_registry")),
    ]
    for i, (lab, rel, left) in enumerate(rows):
        ax.barh(i, rel, color=t["milk"], height=0.5, edgecolor=t["bg"], linewidth=2,
                label="Siguen con ganado, con otra etiqueta" if i == 0 else None)
        ax.barh(i, left, left=rel, color=t["ctx"], height=0.5, edgecolor=t["bg"], linewidth=2,
                label="Desaparecen del registro" if i == 0 else None)
        ax.text(rel / 2, i, es(rel), ha="center", va="center", color="#ffffff", fontweight="bold")
        ax.text(rel + left / 2, i, es(left), ha="center", va="center", color="#ffffff", fontweight="bold")
    ax.set_yticks([0, 1])
    ax.set_yticklabels([r[0] for r in rows], color=t["fg"], fontsize=11)
    ax.set_xlim(0, 11)
    ax.set_xlabel("parcelas", color=t["fg2"])
    ax.legend(loc="lower left", frameon=False, labelcolor=t["fg"], fontsize=9.5, ncol=2, bbox_to_anchor=(-0.02, 1.0))
    titles(fig, t, "La mayoría de las parcelas sigue con ganado",
           "Parcelas que eran de leche en 2023 y ya no lo son en 2025, según lo que hay en ellas en 2025.",
           "Fuente: Open Data Bizkaia, Registro de explotaciones ganaderas, ejercicios 2023 y 2025, emparejados por parcela.")
    save(fig, "g5-destino", theme)


def g6_terneros(t, theme):
    b = pd.read_csv(DER / "births_summary.csv").set_index("ejercicio")
    yrs = [2023, 2024, 2025]
    fig, ax = base(t)
    fig.subplots_adjust(left=0.09, right=0.76, top=0.80, bottom=0.15)
    s1 = b.loc[yrs, "frisona_calves"]
    s2 = b.loc[yrs, "native_total"]
    ax.plot(yrs, s1, color=t["milk"], lw=2.4, marker="o", ms=6, markeredgecolor=t["bg"])
    ax.plot(yrs, s2, color=t["pasture"], lw=2.4, marker="o", ms=6, markeredgecolor=t["bg"])
    for y in (2023, 2025):
        ax.text(y, n(f"rural.births.frisona_calves.{y}") - 230, es(n(f"rural.births.frisona_calves.{y}")),
                ha="center", color=t["fg"], fontweight="bold")
        ax.text(y, n(f"rural.births.native_total.{y}") + 70, es(n(f"rural.births.native_total.{y}")),
                ha="center", color=t["fg"], fontweight="bold")
    ax.text(2025.22, s1.loc[2025], "Frisona\n(raza lechera)", color=t["fg"], va="center", fontsize=9.5)
    ax.text(2025.22, s2.loc[2025], "Terreña, Monchina,\nPirenaica y Betizu", color=t["fg"], va="center", fontsize=9.5)
    ax.set_xticks(yrs)
    ax.set_xlim(2022.8, 2025.2)
    ax.set_ylim(0, 3600)
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: es(v)))
    ax.set_ylabel("terneros nacidos en el año", color=t["fg2"])
    titles(fig, t, "Nacen menos terneros de leche",
           f"Terneros por raza. El total de terneros nacidos apenas cambia: "
           f"{es(n('rural.births.calves.2023'))} en 2023 y {es(n('rural.births.calves.2025'))} en 2025.",
           "Fuente: Open Data Bizkaia, Nacimientos de ganado (2023-2025), un registro por animal.")
    save(fig, "g6-terneros", theme)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for theme, t in THEMES.items():
        for f in (g1_indice, g2_karrantza, g3_leche, g4_censo, g5_destino, g6_terneros):
            f(t, theme)
    (OUT / "ids_usados.json").write_text(json.dumps(sorted(USED), ensure_ascii=False, indent=1))
    print(f"{len(list(OUT.glob('*.png')))} PNG, {len(USED)} ids de numbers.json")


if __name__ == "__main__":
    main()
