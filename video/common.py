"""Shared data access and Spanish/Basque number formatting for the video.

Every figure shown on screen or in the subtitles goes through N(), which reads
data/derived/bus/numbers.json and records the formatted string, so the checker
in render.py can prove that no other number reaches the screen.

Display rounding: the screen shows fewer decimals than numbers.json stores (dec=0 for
large percentages, dec=1 for small ones). N() rounds the stored value to `dec` places,
half away from zero. A stored value that sits exactly on a half at that precision
(9.05 to one decimal) could round either way once the hidden digits are known, so N()
refuses it unless `exact=` passes the unrounded value, itself computed from numbers.json
ids. The exact values stay in numbers.json and in the informe técnico.
"""
import json
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUS = ROOT / "data" / "derived" / "bus"

W, H, FPS = 1920, 1080, 30

NUMBERS = {e["id"]: e for e in json.load(open(BUS / "numbers.json", encoding="utf-8"))}
EVENTS = json.load(open(BUS / "events.json", encoding="utf-8"))

REGISTERED = set()   # formatted strings produced from numbers.json
USED_IDS = set()

MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
         "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
HILABETEAK = ["urtarrila", "otsaila", "martxoa", "apirila", "maiatza", "ekaina",
              "uztaila", "abuztua", "iraila", "urria", "azaroa", "abendua"]

MINUS = "−"


def _int(v):
    return f"{int(round(v)):,}".replace(",", ".")


class HalfwayError(ValueError):
    pass


def _round(v, d, exact=None):
    """abs(v) rounded to d places, half away from zero; refuse a stored half unless exact is given."""
    q = Decimal(1).scaleb(-d)
    x = Decimal(repr(abs(v)))
    if exact is None and (x / q) % 1 == Decimal("0.5"):
        raise HalfwayError(f"{v} sits on a half at {d} decimals: pass exact=")
    if exact is not None:
        e = Decimal(repr(abs(exact)))
        if abs(e - x) > Decimal("0.006"):
            raise ValueError(f"exact={exact} does not match stored {v}")
        x = e
    return x.quantize(q, rounding=ROUND_HALF_UP)


def _dec(v, d, exact=None):
    r = _round(v, d, exact)
    s = f"{r:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return s


def value(i):
    USED_IDS.add(i)
    return NUMBERS[i]["value"]


def N(i, kind="int", dec=2, sign=False, lang="es", exact=None):
    """Format numbers.json entry i. kind: int, pct, dec, eur, month, text. dec: display decimals."""
    v = value(i)
    if kind == "int":
        s = _int(v)
    elif kind == "dec":
        s = _dec(v, dec, exact)
    elif kind == "eur":
        s = _int(v) + " €"
    elif kind == "pct":
        num = _dec(v, dec, exact)
        nz = _round(v, dec, exact) != 0
        sg = ("+" if v > 0 and nz else (MINUS if v < 0 and nz else "")) if sign else ""
        s = f"{sg}{num} %" if lang == "es" else f"{sg}% {num}"
    elif kind == "month":
        y, m = str(v).split("-")
        names = MESES if lang == "es" else HILABETEAK
        s = f"{names[int(m) - 1]} de {y}" if lang == "es" else f"{y}ko {names[int(m) - 1]}"
    elif kind == "text":
        s = str(v)
    else:
        raise ValueError(kind)
    REGISTERED.add(s)
    return s


def count(i, p):
    """Counter on its way to numbers.json entry i (p in 0..1). Final frame == N(i)."""
    v = value(i)
    final = N(i)
    if p >= 1:
        return final
    return _int(v * p)


def event_labels():
    return [e["label_es"] for e in EVENTS]
