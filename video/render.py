"""Render the Bizkaibus data video frame by frame with matplotlib, piped to ffmpeg.

  uv run python video/render.py --check                 # numbers trace to numbers.json, text in frame, no overlaps
  uv run python video/render.py --preview 5 40 100      # PNG stills at those seconds into video/build/preview/
  uv run python video/render.py --jobs 10 --out DIR     # full render: DIR/video_noaudio.mp4

Timings and the numbers.json id of every figure: video/STORYBOARD.md.
"""
import argparse
import json
import math
import re
import subprocess
import sys
from multiprocessing import Pool
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import logging  # noqa: E402
logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.collections import LineCollection  # noqa: E402
from matplotlib.font_manager import FontProperties  # noqa: E402
from matplotlib.patches import FancyBboxPatch, Rectangle  # noqa: E402
from matplotlib.patheffects import withStroke  # noqa: E402
from matplotlib.textpath import TextPath  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import BUS, FPS, H, MINUS, N, REGISTERED, USED_IDS, W, count, event_labels, value, EVENTS  # noqa: E402

# ---------------------------------------------------------------- look
BG = "#111317"
TXT = "#f0efec"
TXT2 = "#c3c2b7"
MUTED = "#8f8e86"
GRID = "#2a2d33"
ORANGE = "#d95926"   # demand (viajes): validated pair with BLUE on the dark surface
BLUE = "#3987e5"     # supply (expediciones, km, flota)
GREYBAR = "#6b6a64"
ORANGE_T = "#f0804f"  # lighter tints for large figures set as text
BLUE_T = "#6aa8f0"

TOTAL = 163.0
SCENES = [  # name, start, end (seconds)
    ("hook", 0, 12), ("title", 12, 18), ("chart", 18, 68), ("supply", 68, 91),
    ("map", 91, 121), ("meaning", 121, 151), ("credits", 151, 163),
]
START = {n: a for n, a, _ in SCENES}

# ---------------------------------------------------------------- data
RM = pd.read_csv(BUS / "riders_month.csv")
MONTHLY = RM["riders"].to_numpy(dtype=float)
NM = len(MONTHLY)
LINES = pd.read_csv(BUS / "lines.csv").set_index("line")
ROUTES = json.load(open(BUS / "routes.geojson", encoding="utf-8"))["features"]
STOPS = json.load(open(BUS / "stops.geojson", encoding="utf-8"))["features"]
COSLAT = math.cos(math.radians(43.25))


def proj(c):
    a = np.asarray(c, dtype=float)
    return np.column_stack([a[:, 0] * COSLAT, a[:, 1]])


ROUTE_XY = []  # (line, group, xy)
for f in ROUTES:
    g = f["geometry"]
    parts = [g["coordinates"]] if g["type"] == "LineString" else g["coordinates"]
    for p in parts:
        ROUTE_XY.append((f["properties"]["line"], f["properties"]["group"], proj(p)))
ALL_XY = np.vstack([xy for _, _, xy in ROUTE_XY])

MUNI_DISPLAY = {"BARAKALDO": "Barakaldo", "BILBAO": "Bilbao", "SESTAO": "Sestao",
                "PORTUGALETE": "Portugalete", "SANTURTZI": "Santurtzi",
                "VALLE DE TRAPAGA-TRAPAGARAN": "Trapagaran", "GETXO": "Getxo"}


def muni_centroid(name):
    pts = [s["geometry"]["coordinates"] for s in STOPS if s["properties"]["municipio"] == name]
    return proj(pts).mean(axis=0)


# unrounded H1 growth from the two numbers.json totals: 9.05 sits on a half at one decimal
H1_EXACT = 100 * (value("riders_h1_2026") / value("riders_h1_2025") - 1)


def month_index(ym):
    y, m = map(int, str(ym).split("-")[:2])
    return (y - 2020) * 12 + (m - 1)


def date_index(d):
    y, m, dd = map(int, d.split("-"))
    return (y - 2020) * 12 + (m - 1) + (dd - 1) / 31


def title_case(s):
    return " ".join(w.capitalize() if w.isupper() else w for w in s.split())


# ---------------------------------------------------------------- easing
def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def prog(t, a, b):
    return clamp((t - a) / (b - a)) if b > a else float(t >= a)


def e_out(x):
    return 1 - (1 - x) ** 3


def e_io(x):
    return 4 * x ** 3 if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2


def e_expo(x):
    return 1.0 if x >= 1 else 1 - 2 ** (-10 * x)


def lerp(a, b, p):
    return a + (b - a) * p


# ---------------------------------------------------------------- stage
_FP = {}


def font(w, size):
    k = (w, size)
    if k not in _FP:
        _FP[k] = FontProperties(family=["Avenir Next", "Arial Unicode MS"], weight=w, size=size * 0.72)
    return _FP[k]


class Ctx:
    def __init__(self, fig, log):
        self.fig, self.log = fig, log
        self.alpha = 1.0
        self.st = None

    def new(self):
        self.fig.clf()

    def stage(self):
        st = self.fig.add_axes([0, 0, 1, 1], zorder=10)
        st.set_xlim(0, W)
        st.set_ylim(H, 0)
        st.axis("off")
        st.patch.set_alpha(0)
        self.st = st
        return st


def txt(c, x, y, s, size, color=TXT, w=500, ha="left", va="baseline", t=None, t0=None,
        dur=0.7, rise=24, alpha=1.0, counter=False, ls=1.25, out=None, halo=4, pad=False):
    if t0 is not None:
        p = e_out(prog(t, t0, t0 + dur))
        if out is not None:
            p *= 1 - e_out(prog(t, out, out + 0.5))
        if p <= 0:
            return None
        alpha *= p
        y += (1 - p) * rise
    a = alpha * c.alpha
    if a <= 0.004:
        return None
    c.log.append((s, counter))
    bbox = dict(boxstyle="round,pad=0.35,rounding_size=0.3", fc=BG, ec="none", alpha=0.88 * a) if pad else None
    return c.st.text(x, y, s, fontproperties=font(w, size), color=color, alpha=a, ha=ha,
                     va=va, linespacing=ls, bbox=bbox, path_effects=[withStroke(linewidth=halo, foreground=BG)])


def rect(c, x, y, w_, h_, color, alpha=1.0, rounded=True, z=1):
    a = alpha * c.alpha
    if a <= 0.004 or w_ <= 0 or h_ <= 0:
        return
    if rounded:
        r = min(4, w_ / 2, h_ / 2)
        p = FancyBboxPatch((x, y), w_, h_, boxstyle=f"round,pad=0,rounding_size={r}",
                           fc=color, ec="none", alpha=a, zorder=z)
    else:
        p = Rectangle((x, y), w_, h_, fc=color, ec="none", alpha=a, zorder=z)
    c.st.add_patch(p)


def chapter(c, t, name, t0=0.1):
    p = e_out(prog(t, t0, t0 + 0.6))
    rect(c, 80, 76, 36 * p, 4, ORANGE, rounded=False)
    txt(c, 80, 112, name.upper(), 22, MUTED, 600, t=t, t0=t0)


def source(c, t, s, t0=0.6, scrim=False):
    if scrim:  # dark strip so the source stays readable over map strokes
        rect(c, 0, 1000, W, H - 1000, BG, alpha=0.92 * prog(t, t0 - 0.3, t0), rounded=False, z=2)
    txt(c, 80, 1042, s, 23, TXT2, 400, t=t, t0=t0, rise=0)


def progress_bar(c, t):
    rect(c, 0, H - 4, W, 4, "#1d2026", rounded=False)
    rect(c, 0, H - 4, W * t / TOTAL, 4, "#3a3e46", rounded=False)


def scene_alpha(t, a, b, fin=0.6, fout=0.6):
    return min(prog(t, a, a + fin), 1 - prog(t, b - fout, b))


# ---------------------------------------------------------------- scenes
def s_hook(c, t):
    cx = W / 2
    txt(c, cx, 230, "BIZKAIA · 2025", 26, TXT2, 600, ha="center", t=t, t0=0.3)
    p = e_expo(prog(t, 0.8, 3.6))
    if t >= 0.8:
        txt(c, cx, 420, count("riders_2025", p), 190, ORANGE_T, 700, ha="center", counter=True)
    txt(c, cx, 505, "viajes en Bizkaibus", 52, TXT, 500, ha="center", t=t, t0=1.4)
    txt(c, cx, 562, f"en las {N('concessions_in_odb_riders')} concesiones que publica Open Data Bizkaia. "
        f"Con las {N('concessions_total')}, el total oficial es {N('official_riders_2025')}.", 30, TXT2, 400,
        ha="center", t=t, t0=2.2)
    x0, bw = 420, 1080
    scale = bw / value("riders_growth_2022_2025_pct")
    rows = [(4.6, "Viajes", "2022-2025", "riders_growth_2022_2025_pct", 0, ORANGE, ORANGE_T, 670),
            (6.4, "Expediciones programadas", "2022-2025 · horario de enero · mismas líneas",
             "trips_matched_growth_2022_2025_pct", 1, BLUE, BLUE_T, 810)]
    for t0, lab, sub, i, d, col, colt, y in rows:
        txt(c, x0, y, lab, 34, TXT, 600, t=t, t0=t0)
        txt(c, x0, y + 36, sub, 24, TXT2, 400, t=t, t0=t0)
        txt(c, x0 + bw, y, N(i, "pct", dec=d, sign=True), 56, colt, 700, ha="right", t=t, t0=t0 + 0.3)
        g = e_io(prog(t, t0 + 0.2, t0 + 1.4))
        rect(c, x0, y + 52, max(scale * value(i) * g, 0), 16, col)
    source(c, t, "Fuente: Open Data Bizkaia (viajeros; expediciones y refuerzos) · Memoria Bizkaibus 2025 "
           "(total oficial)", t0=2.4)


def s_title(c, t):
    cx = W / 2
    txt(c, cx, 390, "BIZKAIBUS 2020-2026, CONTADO CON DATOS ABIERTOS", 24, MUTED, 600,
        ha="center", t=t, t0=0.2)
    txt(c, cx, 540, "Más viajes,", 120, TXT, 700, ha="center", t=t, t0=0.6, rise=40)
    txt(c, cx, 680, "casi las mismas expediciones", 120, BLUE_T, 700, ha="center", t=t, t0=1.3,
        rise=40)
    g = e_io(prog(t, 2.2, 3.2))
    rect(c, cx - 160 * g, 740, 320 * g, 6, ORANGE)


# chart act -------------------------------------------------------------
CH = dict(x=150, y=250, w=1650, h=560)


def chart_axes(c, dim=1.0):
    fig = c.fig
    ax = fig.add_axes([CH["x"] / W, 1 - (CH["y"] + CH["h"]) / H, CH["w"] / W, CH["h"] / H], zorder=1)
    ax.set_xlim(-0.5, NM - 0.5)
    ax.set_ylim(0, 3.6e6)
    ax.patch.set_alpha(0)
    for s in ax.spines.values():
        s.set_visible(False)
    a = c.alpha * dim
    ax.set_yticks([1e6, 2e6, 3e6])
    ax.set_yticklabels(["1 M", "2 M", "3 M"], color=MUTED, alpha=a,
                       fontproperties=font(400, 20))
    ax.set_xticks([12 * k for k in range(7)])
    ax.set_xticklabels([str(2020 + k) for k in range(7)], color=MUTED, alpha=a,
                       fontproperties=font(500, 22))
    ax.tick_params(length=0, pad=10)
    ax.grid(axis="y", color=GRID, lw=1, alpha=a)
    ax.axhline(0, color="#3a3e46", lw=1.5, alpha=a)
    ax.set_axisbelow(True)
    return ax


def to_stage(ax, x, y):
    dx, dy = ax.transData.transform((x, y))
    return dx, H - dy


def draw_line(ax, p, a, color=ORANGE, lw=3.2):
    n = int(math.floor(p))
    xs = list(range(n + 1))
    ys = list(MONTHLY[: n + 1])
    if p > n and n + 1 < NM:
        f = p - n
        xs.append(p)
        ys.append(MONTHLY[n] + (MONTHLY[n + 1] - MONTHLY[n]) * f)
    ax.fill_between(xs, ys, 0, color=color, alpha=0.13 * a, lw=0)
    ax.plot(xs, ys, color=color, lw=lw, alpha=a, solid_capstyle="round", solid_joinstyle="round")
    ax.scatter([xs[-1]], [ys[-1]], s=90, color=color, alpha=a, zorder=5, edgecolors=BG, linewidths=2)
    return xs[-1], ys[-1]


def s_chart(c, t):
    # t is local: 0 = 0:18. Scene 3 (la caída) until 10, scene 4 until 35, scene 5 until 50.
    if t < 10:
        chapter(c, t, "La caída")
    elif t < 35:
        chapter(c, t, "La recuperación", t0=10.1)
    else:
        chapter(c, t, "El récord", t0=35.1)
    txt(c, 80, 190, "Viajes al mes en Bizkaibus", 46, TXT, 700, t=t, t0=0.2)
    txt(c, 80, 232, f"Viajes registrados por título · {N('concessions_in_odb_riders')} de "
        f"{N('concessions_total')} concesiones · 2020-2026", 24, TXT2, 400, t=t, t0=0.4)

    if t < 10:
        p = 11 * e_io(prog(t, 0.8, 5.5))
    else:
        p = 11 + (NM - 1 - 11) * e_io(prog(t, 11, 30))
    dim = 1 - 0.86 * e_io(prog(t, 38.5, 39.5)) * (1 - e_io(prog(t, 48.5, 49.5)))
    ax = chart_axes(c, dim)
    p = max(p, 0.001)

    # events: Bidai point and the Barik discount bands (labels and dates from events.json)
    ev_point = next(e for e in EVENTS if e["kind"] == "point")
    bands = [e for e in EVENTS if e["kind"] == "range"]
    xp = month_index(value("bidai_first_month"))
    ea = c.alpha * (1 - 0.5 * prog(t, 35, 36))
    for k, ev in enumerate(bands):
        xb0, xb1 = date_index(ev["date"]), min(date_index(ev["end"]), NM - 0.5)
        if p > xb0:
            ax.axvspan(xb0, min(p, xb1), color="#ffffff", alpha=(0.07 - 0.03 * k) * ea * dim, lw=0)
    if p >= xp:
        q = c.alpha * prog(p, xp, xp + 1.5)
        ax.axvline(xp, color=TXT2, lw=1.2, ls=(0, (3, 4)), alpha=0.8 * q * dim)

    hx, hy = draw_line(ax, p, c.alpha * dim)

    # scene 3: the April 2020 low
    lo = month_index(value("lowest_month"))
    if 2.5 < p and t < 10.5:
        sx, sy = to_stage(ax, lo, value("lowest_month_riders"))
        q = e_out(prog(t, 2.8, 3.6)) * (1 - prog(t, 9.4, 10))
        if q > 0:
            ax.scatter([lo], [value("lowest_month_riders")], s=600 * q, facecolors="none",
                       edgecolors=TXT, linewidths=2, alpha=q * c.alpha, zorder=6)
        month = N("lowest_month", "month")
        txt(c, sx + 40, sy - 70, month[0].upper() + month[1:], 40, TXT, 700, t=t, t0=3.0, out=9.4)
        txt(c, sx + 40, sy - 28, f"{N('lowest_month_riders')} viajes en todo el mes", 30, ORANGE_T,
            600, t=t, t0=3.3, out=9.4)
        txt(c, 1180, 330, "Antes de la pandemia, enero y febrero\nde 2020 sumaron "
            f"{N('riders_janfeb_2020')} viajes.", 28, TXT2, 400, t=t, t0=5.2, out=9.4)

    # scene 4: year totals row, events, callouts
    for k in range(6):
        y = 2020 + k
        q = prog(p, 12 * k + 10.6, 12 * k + 11.6) if k else prog(t, 10.3, 11.3)
        if q <= 0:
            continue
        sx, _ = to_stage(ax, 12 * k + 5.5, 0)
        txt(c, sx, 905, str(y), 22, MUTED, 600, ha="center", alpha=q * dim)
        txt(c, sx, 945, N(f"riders_{y}"), 30, TXT, 600, ha="center", alpha=q * dim)
    txt(c, 80, 990, "Viajes por año", 22, MUTED, 400, t=t, t0=10.5, rise=0)

    if p >= xp and t < 35.5:
        sx, sy = to_stage(ax, xp, 3.45e6)
        m = N("bidai_first_month", "month")
        txt(c, sx - 16, sy, m[0].upper() + m[1:], 26, TXT, 700, ha="right", va="top", t=t,
            t0=19.6, out=35, pad=True)
        txt(c, sx - 16, sy + 50, ev_point["label_es"].replace(" empiezan", "\nempiezan"), 22, TXT2,
            400, ha="right", va="top", t=t, t0=19.9, out=35, pad=True)
        for k, ev in enumerate(bands):
            bx, _ = to_stage(ax, date_index(ev["date"]), 0)
            txt(c, bx + 12, sy + 380, ev["label_es"].replace(" en ", "\nen "), 22, TXT2, 400,
                va="top", t=t, t0=22.0 + 1.2 * k, out=35, pad=True)
    # callouts in the free upper-left band, above the 2020-2022 line
    txt(c, 240, 300, "2024 frente a 2023", 30, TXT2, 600, t=t, t0=23.5, out=34.5)
    txt(c, 240, 362, f"{N('riders_growth_2023_2024_pct', 'pct', dec=0, sign=True)} de viajes", 56, ORANGE_T,
        700, t=t, t0=23.8, out=34.5)
    txt(c, 240, 410, f"Bidai en 2025: {N('bidai_riders_2025')} viajes "
        f"({N('bidai_share_2025_pct', 'pct', dec=1)})", 26, TXT2, 400, t=t, t0=27.0, out=34.5)

    # scene 5: the record and the baseline
    pk = month_index(value("record_month"))
    if t >= 35:
        sx, sy = to_stage(ax, pk, value("record_month_riders"))
        q = e_out(prog(t, 35.6, 36.4)) * dim
        ax.scatter([pk], [value("record_month_riders")], s=700 * q, facecolors="none",
                   edgecolors=TXT, linewidths=2, alpha=q * c.alpha, zorder=6)
        m = N("record_month", "month")
        txt(c, sx - 40, sy - 64, m[0].upper() + m[1:], 40, TXT, 700, ha="right", t=t, t0=36.0,
            out=38.4, pad=True)
        txt(c, sx - 40, sy - 8, f"{N('record_month_riders')} viajes, récord de la serie", 30,
            ORANGE_T, 600, ha="right", t=t, t0=36.4, out=38.4, pad=True)
        # baseline beat: the chart dims, two bars compare Jan-Feb 2020 with Jan-Feb 2026
        bq_out = prog(t, 48.5, 49.3)
        txt(c, 200, 370, "¿Solo la vuelta tras la pandemia? No.", 56, TXT, 700, t=t, t0=39.0, out=48.6)
        sc = 1000 / 6.0e6
        for k, (lab, i, col) in enumerate([("ene-feb 2020", "riders_janfeb_2020", GREYBAR),
                                           ("ene-feb 2026", "riders_janfeb_2026", ORANGE)]):
            t0 = 39.6 + 0.6 * k
            y = 430 + 90 * k
            txt(c, 200, y + 34, lab, 30, TXT2, 600, t=t, t0=t0, out=48.6)
            g = e_io(prog(t, t0 + 0.2, t0 + 1.2)) * (1 - bq_out)
            rect(c, 420, y, sc * value(i) * g, 44, col)
            txt(c, 420 + sc * value(i) * g + 18, y + 36, N(i), 34, TXT, 700,
                alpha=prog(t, t0 + 0.6, t0 + 1.1) * (1 - bq_out))
        txt(c, 200, 670, N("riders_janfeb_2026_vs_2020_pct", "pct", dec=0, sign=True), 64, ORANGE_T, 700, t=t,
            t0=41.6, out=48.6)
        txt(c, 440, 670, "más que en enero y febrero de 2020, antes de la pandemia", 28, TXT2, 400, t=t,
            t0=41.8, out=48.6)
        txt(c, 200, 750, N("riders_h1_growth_2026_vs_2025_pct", "pct", dec=1, sign=True, exact=H1_EXACT), 48,
            ORANGE_T, 700, t=t, t0=43.6, out=48.6)
        txt(c, 440, 750, "de enero a junio de 2026, frente al mismo periodo de 2025", 28, TXT2, 400, t=t,
            t0=43.8, out=48.6)
    source(c, t, "Fuente: Open Data Bizkaia · Bizkaibus, personas viajeras por tipo de título "
           "(2020-2026) · Bidai y descuentos Barik: Deia, Orain, COPE, bizkaia.eus" if t > 10 else
           "Fuente: Open Data Bizkaia · Bizkaibus, personas viajeras por tipo de título (2020-2026)")


# supply ----------------------------------------------------------------
def s_supply(c, t):
    chapter(c, t, "La oferta")
    a6 = 1 - prog(t, 13.4, 14.0)
    base = c.alpha
    c.alpha = base * a6
    if c.alpha > 0:
        txt(c, 80, 200, "¿Y el servicio?", 72, TXT, 700, t=t, t0=0.2)
        txt(c, 80, 250, "Crecimiento de la demanda y de la oferta, con el mismo periodo y el mismo perímetro",
            26, TXT2, 400, t=t, t0=0.5)
        x0 = 80
        scale = 1400 / 45.0
        groups = [
            (330, 0.9, f"2022-2025 · las {N('lines_with_riders_2025')} líneas con viajeros en Open Data Bizkaia", [
                ("Viajes", "riders_growth_2022_2025_pct", 0, ORANGE, ORANGE_T),
                ("Expediciones programadas (horario de enero, con refuerzos)", "trips_matched_growth_2022_2025_pct",
                 1, BLUE, BLUE_T)]),
            (600, 3.6, "2023-2025 · toda la red, 6 concesiones (memorias Bizkaibus)", [
                ("Viajeros", "official_riders_growth_2023_2025_pct", 0, ORANGE, ORANGE_T),
                ("Kilómetros recorridos", "official_km_growth_2023_2025_pct", 1, BLUE, BLUE_T)]),
        ]
        for gy, gt0, head, rows in groups:
            txt(c, x0, gy, head, 24, MUTED, 600, t=t, t0=gt0)
            for k, (lab, i, d, col, colt) in enumerate(rows):
                t0 = gt0 + 0.4 + 1.0 * k
                y = gy + 60 + 105 * k
                txt(c, x0, y, lab, 32, TXT, 600, t=t, t0=t0)
                g = e_io(prog(t, t0 + 0.2, t0 + 1.3))
                bw = scale * value(i) * g
                rect(c, x0, y + 16, bw, 26, col)
                txt(c, x0 + bw + 18, y + 40, N(i, "pct", dec=d, sign=True), 40, colt, 700,
                    alpha=prog(t, t0 + 0.3, t0 + 0.9))
        txt(c, x0, 905, f"Flota: de {N('fleet_2024_01_01')} autobuses (enero de 2024) a {N('fleet_2025_12_31')} "
            "(diciembre de 2025)", 30, BLUE_T, 600, t=t, t0=6.6)
        txt(c, x0, 965, "Más autobuses y más kilómetros, pero casi las mismas expediciones.", 34, TXT,
            600, t=t, t0=8.0)
    c.alpha = base * prog(t, 13.8, 14.4)
    if c.alpha > 0:
        txt(c, 80, 200, "Viajes por expedición programada", 60, TXT, 700, t=t, t0=14.0)
        txt(c, 80, 248, f"Media anual en las {N('lines_with_riders_2025')} líneas con datos de viajeros "
            "en Open Data Bizkaia · expediciones del horario de enero", 26, TXT2, 400, t=t, t0=14.2)
        base_y, sc = 840, 440 / 30.0
        for k, y in enumerate(range(2021, 2026)):
            i = f"riders_per_trip_matched_{y}"
            x = 300 + 270 * k
            t0 = 14.6 + 0.35 * k
            g = e_io(prog(t, t0, t0 + 1.0))
            hgt = sc * value(i) * g
            rect(c, x, base_y - hgt, 150, hgt, ORANGE)
            txt(c, x + 75, base_y - hgt - 18, N(i, "dec", dec=0), 40, TXT, 700, ha="center",
                alpha=prog(t, t0 + 0.6, t0 + 1.1))
            txt(c, x + 75, base_y + 44, str(y), 26, MUTED, 600, ha="center", alpha=prog(t, t0, t0 + 0.4))
        rect(c, 260, base_y, 1340, 2, "#3a3e46", rounded=False)
        txt(c, 80, 980, "No es ocupación: no hay datos de aforo, de horas punta ni por parada.", 30, TXT,
            600, t=t, t0=17.6)
    c.alpha = base
    source(c, t, "Fuente: Open Data Bizkaia (personas viajeras; expediciones y refuerzos planificados) · "
           "Memorias Bizkaibus 2024 y 2025 (viajeros, km y flota)")


# map -------------------------------------------------------------------
def bounds(xy, pad=1.25):
    lo, hi = xy.min(axis=0), xy.max(axis=0)
    c_ = (lo + hi) / 2
    w = (hi[0] - lo[0]) * pad
    h = (hi[1] - lo[1]) * pad
    w = max(w, h * W / H)
    return c_, w


A3136 = [xy for ln, _, xy in ROUTE_XY if ln == "A3136"]
A31 = [xy for ln, g, xy in ROUTE_XY if g == "A31" and ln != "A3136"]
CAM_ALL = bounds(ALL_XY, 1.05)
CAM_A3136 = bounds(np.vstack(A3136), 1.5)
CAM_A31 = bounds(np.vstack(A31 + A3136), 1.6)


def cam_shift(cam, frac=0.17):
    (cx, cy), w = cam
    return np.array([cx + frac * w, cy]), w


def polyline_part(xy, f):
    if f >= 1:
        return xy
    seg = np.hypot(*np.diff(xy, axis=0).T)
    cum = np.concatenate([[0], np.cumsum(seg)])
    L = cum[-1] * f
    k = np.searchsorted(cum, L)
    if k == 0:
        return xy[:1]
    r = (L - cum[k - 1]) / max(seg[k - 1], 1e-12)
    pt = xy[k - 1] + (xy[k] - xy[k - 1]) * r
    return np.vstack([xy[:k], pt])


_a3136_all = proj([s["geometry"]["coordinates"] for s in STOPS if "A3136" in s["properties"]["lines"]])
_a3136_v = np.vstack(A3136)
A3136_STOPS = _a3136_all[[np.min(np.hypot(*(_a3136_v - q).T)) < 0.0012 for q in _a3136_all]]
A3136_EAST = _a3136_v[np.argmax(_a3136_v[:, 0])]


def s_map(c, t):
    # local t: 0 = 1:31; A3136 until 20, A31 until 30
    k1 = e_io(prog(t, 1.5, 5.5))
    k2 = e_io(prog(t, 19.5, 23.0))
    c0, w0 = CAM_ALL
    c1, w1 = cam_shift(CAM_A3136)
    c2, w2 = cam_shift(CAM_A31, 0.2)
    cc = lerp(lerp(np.array(c0), c1, k1), c2, k2)
    # zoom in log space so it feels constant speed
    w = math.exp(lerp(lerp(math.log(w0), math.log(w1), k1), math.log(w2), k2))
    h = w * H / W
    mx = c.fig.add_axes([0, 0, 1, 1], zorder=0)
    mx.set_xlim(cc[0] - w / 2, cc[0] + w / 2)
    mx.set_ylim(cc[1] - h / 2, cc[1] + h / 2)
    mx.axis("off")
    mx.patch.set_alpha(0)
    a = c.alpha
    lw_base = lerp(0.9, 1.6, k1)
    mx.add_collection(LineCollection([xy for _, _, xy in ROUTE_XY], colors="#3d424b",
                                     linewidths=lw_base, alpha=a, capstyle="round"))
    q31 = prog(t, 20.5, 22.5)
    if q31 > 0:
        mx.add_collection(LineCollection(A31, colors=ORANGE, linewidths=2.4, alpha=0.75 * q31 * a,
                                         capstyle="round"))
    f = e_io(prog(t, 5.0, 10.0))
    if f > 0:
        mx.add_collection(LineCollection([polyline_part(xy, f) for xy in A3136], colors=ORANGE_T,
                                         linewidths=5, alpha=a, capstyle="round"))
    qs = prog(t, 9.5, 11) * (1 - 0.6 * q31)
    if qs > 0:
        mx.scatter(A3136_STOPS[:, 0], A3136_STOPS[:, 1], s=22, color=TXT, alpha=qs * a, zorder=5, lw=0)

    def at(xy):
        dx, dy = mx.transData.transform(xy)
        return dx, H - dy

    # map labels
    sx, sy = at(A3136_EAST)
    txt(c, sx + 18, sy + 10, "A3136", 30, TXT, 700, t=t, t0=9.0, out=19.6)
    munis = [m.strip() for m in N("a31_municipios", "text").split(";")]
    for k, m in enumerate(munis):
        mx_, my_ = at(muni_centroid(m))
        txt(c, mx_, my_, MUNI_DISPLAY.get(m, title_case(m)), 26, TXT, 600, ha="center", t=t,
            t0=22.6 + 0.15 * k)

    # side panel
    pa = e_out(prog(t, 0.5, 1.5))
    rect(c, 1240, 0, W - 1240, H, BG, alpha=0.95 * pa, rounded=False, z=0)
    X = 1300
    # «Sin cambios» stands for a numbers.json value of exactly 0.0
    A3136_TRIPS = "Sin cambios" if value("a3136_trips_growth_2022_2025_pct") == 0 else \
        N("a3136_trips_growth_2022_2025_pct", "pct", dec=1, sign=True)
    if t < 20:
        chapter(c, t, "Una línea")
        txt(c, X, 250, "Línea A3136", 64, TXT, 700, t=t, t0=1.2, out=19.4)
        txt(c, X, 300, title_case(LINES.loc["A3136", "name"]).replace(" - ", " – "), 30, TXT2, 500, t=t,
            t0=1.4, out=19.4)
        rows = [
            (6.0, "Viajes, 2022 → 2025", f"{N('a3136_riders_2022')} → {N('a3136_riders_2025')}", TXT, 40,
             f"{N('a3136_riders_growth_2022_2025_pct', 'pct', dec=0, sign=True)}", ORANGE_T),
            (8.6, "Expediciones programadas (enero), 2022-2025", A3136_TRIPS, BLUE_T, 48, None, None),
            (11.2, "Kilómetros recorridos, 2024-2025",
             N("a3136_km_growth_2024_2025_pct", "pct", dec=1, sign=True), BLUE_T, 48, None, None),
        ]
        y = 395
        for t0, lab, val, col, sz, extra, ecol in rows:
            txt(c, X, y, lab, 24, MUTED, 500, t=t, t0=t0, out=19.4)
            txt(c, X, y + 56, val, sz, col, 700, t=t, t0=t0 + 0.2, out=19.4)
            if extra:
                txt(c, X, y + 110, extra, 44, ecol, 700, t=t, t0=t0 + 0.5, out=19.4)
                y += 60
            y += 130
        txt(c, X, 872, N("a3136_riders_per_trip_2025", "dec", dec=1), 84, ORANGE_T, 700, t=t, t0=13.8, out=19.4)
        txt(c, X, 900, "viajes por expedición programada en 2025.\nNo es ocupación.", 24, TXT2, 400,
            va="top", t=t, t0=14.1, out=19.4)
    else:
        chapter(c, t, "Las líneas A31", t0=20.1)
        txt(c, X, 250, "Las líneas A31", 64, TXT, 700, t=t, t0=20.4)
        txt(c, X, 300, f"{N('a31_lines')} líneas con viajeros", 30, TXT2, 500, t=t, t0=20.6)
        txt(c, X, 420, "Viajes, 2022-2025", 24, MUTED, 500, t=t, t0=21.4)
        txt(c, X, 480, N("a31_riders_growth_2022_2025_pct", "pct", dec=0, sign=True), 56, ORANGE_T, 700, t=t, t0=21.6)
        txt(c, X, 570, "Expediciones programadas (enero), 2022-2025", 24, MUTED, 500, t=t, t0=23.0)
        txt(c, X, 630, N("a31_trips_growth_2022_2025_pct", "pct", dec=1, sign=True), 56, BLUE_T, 700, t=t, t0=23.2)
        txt(c, X, 720, "Viajes por expedición programada", 24, MUTED, 500, t=t, t0=24.6)
        txt(c, X, 780, f"{N('a31_riders_per_trip_2022', 'dec', dec=0)} → {N('a31_riders_per_trip_2025', 'dec', dec=0)}", 56,
            TXT, 700, t=t, t0=24.8)
        txt(c, X, 818, "2022 → 2025", 22, MUTED, 400, t=t, t0=24.9)
    source(c, t, "Fuente: Open Data Bizkaia (rutas y paradas; personas viajeras; expediciones y refuerzos) · "
           "Memorias Bizkaibus 2024 y 2025 (km recorridos)", scrim=True)


# meaning ---------------------------------------------------------------
def s_meaning(c, t):
    chapter(c, t, "Qué significa")
    L, R = 80, 1000
    txt(c, L, 220, "Lo que dicen los datos", 46, ORANGE_T, 700, t=t, t0=0.3)
    txt(c, R, 220, "Lo que no dicen", 46, BLUE_T, 700, t=t, t0=0.6)
    left = [(1.0, "Los viajes crecen mucho más que\nlas expediciones programadas."),
            (4.6, "El salto de 2024 coincide con la\nllegada de Bidai. El descuento en\nBarik ya regía desde 2022.")]
    right = [(9.6, "Si los autobuses van llenos: viajes\npor expedición no es ocupación."),
             (13.2, "Cuántas personas viajan: se cuentan\nviajes por título, no personas."),
             (16.8, "Los cambios de horario durante el año:\nlas expediciones son las de enero."),
             (20.2, "Cuánto pesan los descuentos.")]
    for col, items, x, step in ((ORANGE, left, L, 160), (BLUE, right, R, 125)):
        for k, (t0, s) in enumerate(items):
            y = 285 + step * k
            nl = s.count("\n")
            rect(c, x, y + 4, 6, 36 + 40 * nl, col, alpha=prog(t, t0, t0 + 0.5))
            txt(c, x + 30, y, s, 30, TXT, 500, va="top", t=t, t0=t0)
    txt(c, L, 860, f"En 2026, las expediciones programadas crecen un "
        f"{N('trips_growth_2025_2026_pct', 'pct', dec=1)}; los viajes de enero a junio, un "
        f"{N('riders_h1_growth_2026_vs_2025_pct', 'pct', dec=1, exact=H1_EXACT)}.", 32, TXT2, 500, t=t, t0=22.4)
    txt(c, L, 940, "¿Crecerá la oferta al ritmo de los viajes?", 52, TXT, 700, t=t, t0=25.6)
    source(c, t, "Fuente: Open Data Bizkaia (personas viajeras; expediciones y refuerzos planificados) · "
           "Memorias Bizkaibus 2024 y 2025", t0=1.0)


# credits ---------------------------------------------------------------
def s_credits(c, t):
    L, R = 80, 1000
    txt(c, L, 150, "Más viajes, casi las mismas expediciones", 50, TXT, 700, t=t, t0=0.2)
    rect(c, L, 180, 120 * e_io(prog(t, 0.5, 1.3)), 4, ORANGE)
    txt(c, L, 260, "DATOS · OPEN DATA BIZKAIA", 22, MUTED, 600, t=t, t0=0.6)
    data = ["«Bizkaibus - Líneas, paradas, horarios y otra información de interés»",
            "      › personas viajeras por tipo de título (2020-2026)",
            "«Bizkaibus - Expediciones y Refuerzos» › expediciones y refuerzos planificados (2021-2026)",
            "«Información geográfica de rutas y paradas de Bizkaibus»"]
    for k, s in enumerate(data):
        txt(c, L, 310 + 46 * k, s, 27, TXT, 500, t=t, t0=0.8 + 0.2 * k)
    txt(c, L, 560, "FUENTES COMPLEMENTARIAS", 22, MUTED, 600, t=t, t0=1.8)
    txt(c, L, 608, "Memorias Bizkaibus 2024 y 2025 (bizkaia.eus): total oficial, viajeros de la red, km y flota", 26,
        TXT2, 400, t=t, t0=2.0)
    txt(c, L, 652, "Bidai y descuentos en Barik: Deia, Orain, COPE y bizkaia.eus (Bizkaibus)", 26, TXT2, 400,
        t=t, t0=2.2)
    txt(c, L, 760, "HERRAMIENTAS", 22, MUTED, 600, t=t, t0=2.6)
    txt(c, L, 808, "Python (pandas, NumPy, Matplotlib) y FFmpeg. Música original sintetizada por código.", 26,
        TXT2, 400, t=t, t0=2.8)
    txt(c, R + 300, 760, "ELABORACIÓN", 22, MUTED, 600, t=t, t0=3.4)
    txt(c, R + 300, 820, "Sergio Fernández Rubio", 44, TXT, 700, t=t, t0=3.6)
    txt(c, L, 980, "Reto de Periodismo de Datos 2026 · Diputación Foral de Bizkaia · Open Data Bizkaia", 23,
        TXT2, 400, t=t, t0=4.2, rise=0)


SCENE_FN = {"hook": s_hook, "title": s_title, "chart": s_chart, "supply": s_supply, "map": s_map,
            "meaning": s_meaning, "credits": s_credits}


def draw(c, t):
    c.new()
    c.stage()
    for name, a, b in SCENES:
        if a <= t < b or (name == "credits" and t >= a):
            fin = 0.8 if name == "hook" else 0.6
            fout = 1.5 if name == "credits" else 0.6
            c.alpha = scene_alpha(t, a, b, fin, fout)
            SCENE_FN[name](c, t - a)
    c.alpha = 1.0
    progress_bar(c, t)


# ---------------------------------------------------------------- outputs
def make_fig():
    return plt.figure(figsize=(W / 100, H / 100), dpi=100, facecolor=BG)


def render_chunk(args):
    a, b, out = args
    fig = make_fig()
    c = Ctx(fig, [])
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-an", "-c:v", "libx264", "-preset", "slow",
           "-crf", "16", "-threads", "3", "-pix_fmt", "yuv420p", "-profile:v", "high", "-g", "60", "-bf", "2",
           "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", out]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(a, b):
        draw(c, i / FPS)
        c.log.clear()
        fig.canvas.draw()
        proc.stdin.write(fig.canvas.buffer_rgba().tobytes())
    proc.stdin.close()
    assert proc.wait() == 0, out
    return out


ALLOWED_PHRASES = ["1 M", "2 M", "3 M"]


def numeric_tokens(s):
    return [m.strip(".,") for m in re.findall(r"[+\-−]?\d[\d.,]*", s)]


def ink_boxes(tx, renderer):
    """Tight ink box of each line of a text in display pixels (window extents carry the font's
    full ascent and descent, about twice the glyph height, so they overlap where the ink does not)."""
    _, info, _ = tx._get_layout(renderer)
    px, py = tx.get_transform().transform(tx.get_unitless_position())
    k = renderer.dpi / 72
    out = []
    for line, _, (x, y) in info:
        if line.strip():
            e = TextPath((0, 0), line, prop=tx.get_fontproperties()).get_extents()
            out.append((px + x + e.x0 * k, py + y + e.y0 * k, px + x + e.x1 * k, py + y + e.y1 * k))
    return out


def check():
    """Draw every 3rd frame; fail on any number not from numbers.json, on text outside the frame, on
    two visible texts (alpha >= 0.5) whose boxes overlap, and on a padded text's backing box that
    covers the ink of another visible text."""
    fig = make_fig()
    log = []
    c = Ctx(fig, log)
    bad, overflow, overlap = [], [], []
    renderer = fig.canvas.get_renderer()
    for i in range(0, int(TOTAL * FPS), 3):
        draw(c, i / FPS)
        if i % 15 == 0:
            boxes, pads = [], []
            for n, tx in enumerate(c.st.texts):
                bb = tx.get_window_extent(renderer)
                if bb.x0 < -1 or bb.x1 > W + 1 or bb.y0 < -1 or bb.y1 > H + 1:
                    overflow.append((i / FPS, tx.get_text()[:60], [round(v) for v in bb.extents]))
                if (tx.get_alpha() or 0) >= 0.5:
                    boxes += [(tx.get_text(), b, n) for b in ink_boxes(tx, renderer)]
                    if tx.get_bbox_patch() is not None:
                        tx.update_bbox_position_size(renderer)
                        pads.append((tx.get_text(), tx.get_bbox_patch().get_window_extent(renderer).extents, n))
            for k, (s1, b1, _) in enumerate(boxes):
                for s2, b2, _ in boxes[k + 1:]:
                    if s1 == s2:
                        continue  # lines of the same text block
                    ox = min(b1[2], b2[2]) - max(b1[0], b2[0])
                    oy = min(b1[3], b2[3]) - max(b1[1], b2[1])
                    if ox > 2 and oy > 2:
                        overlap.append((i / FPS, s1[:40], s2[:40]))
            for s1, b1, n1 in pads:  # an opaque pad hides the ink of any text drawn before it
                for s2, b2, n2 in boxes:
                    if s1 == s2 or n2 > n1:
                        continue
                    ox = min(b1[2], b2[2]) - max(b1[0], b2[0])
                    oy = min(b1[3], b2[3]) - max(b1[1], b2[1])
                    if ox > 0 and oy > 0:
                        overlap.append((i / FPS, "pad of " + s1[:34], s2[:40]))
    reg_tokens = set()
    for s in REGISTERED:
        reg_tokens.update(numeric_tokens(s))
    allowed_text = event_labels() + ALLOWED_PHRASES
    seen = set()
    for s, is_counter in log:
        if is_counter or s in seen:
            continue
        seen.add(s)
        r = s.replace("\n", " ")
        r = re.sub(r"\b20(19|2[0-6])-20(19|2[0-6])\b", " ", r)
        for a_ in sorted(allowed_text, key=len, reverse=True):
            r = r.replace(a_, " ")
        r = re.sub(r"\bA\d{2,4}\b", " ", r)
        for tok in numeric_tokens(r):
            if tok in reg_tokens:
                continue
            if re.fullmatch(r"20(19|2[0-6])", tok) or re.fullmatch(r"20(19|2[0-6])-20(19|2[0-6])", tok):
                continue
            bad.append((tok, s))
    print(f"checked {len(seen)} distinct strings, {len(USED_IDS)} numbers.json ids used")
    out = Path(__file__).resolve().parent / "numbers_used.json"
    json.dump(sorted(USED_IDS), open(out, "w"), indent=1)
    for tok, s in bad:
        print("UNTRACED NUMBER", repr(tok), "in", repr(s))
    for o in overflow[:40]:
        print("TEXT OUTSIDE FRAME", o)
    for o in overlap[:40]:
        print("TEXTS OVERLAP", o)
    if bad or overflow or overlap:
        sys.exit(1)
    print("check OK")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--preview", nargs="*", type=float)
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--out", default=str(Path(__file__).resolve().parent / "build"))
    ap.add_argument("--start", type=float, default=0)
    ap.add_argument("--end", type=float, default=TOTAL)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    if a.check:
        return check()
    if a.preview is not None:
        fig = make_fig()
        c = Ctx(fig, [])
        (out / "preview").mkdir(exist_ok=True)
        for s in a.preview:
            draw(c, s)
            p = out / "preview" / f"t{s:06.2f}.png"
            fig.savefig(p, dpi=100, facecolor=BG)
            print(p)
        return
    f0, f1 = int(a.start * FPS), int(a.end * FPS)
    n = a.jobs
    bounds_ = [f0 + (f1 - f0) * k // n for k in range(n + 1)]
    chunks = [(bounds_[k], bounds_[k + 1], str(out / f"seg{k:02d}.mp4")) for k in range(n)]
    with Pool(n) as pool:
        segs = pool.map(render_chunk, chunks)
    lst = out / "segments.txt"
    lst.write_text("".join(f"file '{Path(s).name}'\n" for s in segs))
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0",
                    "-i", str(lst), "-c", "copy", str(out / "video_noaudio.mp4")], check=True)
    print(out / "video_noaudio.mp4")


if __name__ == "__main__":
    main()
