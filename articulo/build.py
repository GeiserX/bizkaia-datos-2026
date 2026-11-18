"""Construye la entrega (c) a partir de articulo/articulo.md.

1. Comprueba que cada cifra del texto procede de data/derived/rural/numbers.json (o es una fecha)
   y escribe la tabla de trazabilidad articulo/trazabilidad.csv. Si alguna cifra no se encuentra, se detiene.
2. Comprueba las afirmaciones vetadas (README del repositorio, «BANNED CLAIMS»).
3. Genera articulo/index.html, autocontenido: gráficos incrustados, tema oscuro por defecto,
   hoja de estilo de impresión clara (los gráficos claros sustituyen a los oscuros al imprimir).

    uv run python articulo/build.py            # comprobar y generar
    uv run python articulo/build.py --selftest # control negativo: un texto con cifras falsas debe fallar

Etiqueta de id. Un número puede llevar justo detrás su id en un comentario HTML: «47<!--rural.karrantza_dairy_records.2025-->».
Es obligatoria cuando la cifra es un entero menor que 100 o cuando su valor coincide con más de un id: así una cifra
pequeña no «encuentra» un id ajeno por casualidad. La etiqueta debe existir y su valor debe escribirse como esa cifra.
Los comentarios se quitan al generar la página.

La sección «Fuentes» (títulos de prensa citados literalmente) queda fuera de la comprobación de cifras.
"""
from __future__ import annotations

import base64
import csv
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "articulo"
# Cifras del pipeline y cifras propias del artículo (articulo/cifras.py, ids «art.*»).
NUMBERS = (json.loads((ROOT / "data/derived/rural/numbers.json").read_text())
           + json.loads((ART / "numbers.json").read_text()))
BY_ID = {e["id"]: e for e in NUMBERS}

MESES = "enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|octubre|noviembre|diciembre"
BANNED = [
    (r"\bcierran\b", "«cierran»: las explotaciones dejan la leche, no cierran"),
    (r"una de cada siete", "«una de cada siete» granjas cierra"),
    (r"cierres? de (las )?(explotaciones|granjas)(?! lácteas en Bizkaia)", "cierres de explotaciones"),
    (r"Margen Izquierda", "Margen Izquierda"),
    (r"gallinas|huev", "el desplome de gallinas no es un hallazgo"),
    (r"\b\d[\d.]* vacas\b(?! lecheras)", "las cabezas del registro no son vacas"),
]


def es_forms(v: float, unit: str) -> set[str]:
    """Formas españolas aceptadas para un valor de numbers.json."""
    out = set()

    def fmt(x: float, dec: int) -> str:
        s = f"{abs(x):,.{dec}f}".replace(",", "X").replace(".", ",").replace("X", ".")
        return s

    if unit == "%" or not float(v).is_integer():
        out.add(fmt(v, 1))
    if float(v).is_integer():
        out.add(fmt(v, 0))
        if abs(v) < 10000:
            out.add(str(int(abs(v))))
    if unit == "miles de litros":  # se escribe en millones con un decimal
        out.add(fmt(round(v / 1000, 1), 1))
    return out


INDEX: dict[str, list[str]] = {}
for e in NUMBERS:
    for f in es_forms(e["value"], e["unit"]):
        INDEX.setdefault(f, []).append(e["id"])

# Detrás de la cifra puede ir texto pegado (sufijos en euskera: «78tik»), pero no otra cifra ni «/».
NUM_RE = re.compile(r"(?<![\w/.,])(\d{1,3}(?:\.\d{3})+|\d+)(,\d+)?(?![\d/]|[.,]\d)")
TAG_RE = re.compile(r"<!--\s*([\w.ñ-]+)\s*-->")
COMMENT_RE = re.compile(r"<!--.*?-->")


def body_for_check(md: str) -> str:
    md = md.split("\n## Fuentes", 1)[0]
    md = re.sub(r"https?://\S+", " ", md)
    md = re.sub(r"\(fig/[^)]+\)", " ", md)
    return md


def needs_tag(tok: str) -> bool:
    small = "," not in tok and int(tok.replace(".", "")) < 100
    return small or len(set(INDEX.get(tok, []))) > 1


def check_numbers(md: str) -> tuple[list[dict], list[str]]:
    rows, bad = [], []
    for ln, raw in enumerate(body_for_check(md).splitlines(), 1):
        spans = [c.span() for c in COMMENT_RE.finditer(raw)]
        clean = COMMENT_RE.sub("", raw)
        for m in NUM_RE.finditer(raw):
            if any(a <= m.start() < b for a, b in spans):
                continue
            tok = m.group(0)
            line = raw
            tag = TAG_RE.match(raw, m.end())
            tail = COMMENT_RE.sub("", raw[m.end():m.end() + 140])[:20]
            head = raw[max(0, m.start() - 12):m.start()]
            if re.fullmatch(r"(19[89]\d|20[0-3]\d)", tok):
                kind, ids = "año", []
            elif re.match(rf"\s+de\s+({MESES})", tail):
                kind, ids = "día", []
            elif tok == "100" and re.search(r"=\s*$", head):
                kind, ids = "base del índice", []
            elif re.search(r"Gráfico\s+$", head):
                kind, ids = "número de gráfico", []
            elif tok == "10" and re.match(r"\s+o más terneros", tail):
                kind, ids = "umbral (definición de rural.births.dairy_proxy_farms)", ["rural.births.dairy_proxy_farms.2023"]
            elif tag:
                tid = tag.group(1)
                if tid not in BY_ID:
                    kind, ids = "SIN ORIGEN", []
                    bad.append(f"línea {ln}: «{tok}» lleva el id {tid}, que no existe")
                elif tok not in es_forms(BY_ID[tid]["value"], BY_ID[tid]["unit"]):
                    kind, ids = "SIN ORIGEN", []
                    bad.append(f"línea {ln}: «{tok}» no es el valor de {tid} ({BY_ID[tid]['value']})")
                else:
                    kind, ids = "cifra (etiquetada)", [tid]
            elif tok in INDEX and needs_tag(tok):
                kind, ids = "SIN ORIGEN", []
                bad.append(f"línea {ln}: «{tok}» necesita etiqueta de id (candidatos: {', '.join(sorted(set(INDEX[tok]))[:5])}): …{clean[max(0, m.start() - 50):m.end() + 30]}…")
            elif tok in INDEX:
                kind, ids = "cifra", INDEX[tok]
            else:
                kind, ids = "SIN ORIGEN", []
                bad.append(f"línea {ln}: «{tok}» en: …{line[max(0, m.start() - 50):m.end() + 30]}…")
            ctx = COMMENT_RE.sub("", raw[max(0, m.start() - 60):m.end() + 160])
            rows.append({"linea": ln, "cifra": tok, "tipo": kind, "ids": " | ".join(ids[:6]),
                         "contexto": ctx[:100].strip()})
    return rows, bad


def check_banned(md: str) -> list[str]:
    body = COMMENT_RE.sub("", md.split("\n## Fuentes", 1)[0])
    hits = []
    for pat, why in BANNED:
        for m in re.finditer(pat, body, flags=re.I):
            hits.append(f"vetado ({why}): …{body[max(0, m.start() - 40):m.end() + 40]}…")
    return hits


# ---------- Markdown mínimo → HTML (solo lo que usa articulo.md) ----------

def inline(s: str) -> str:
    s = COMMENT_RE.sub("", s)
    s = html.escape(s, quote=False)
    s = s.replace(" %", "\u00a0%")
    s = re.sub(r"% (?=\d)", "%\u00a0", s)  # euskera: «% 15,4»
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"\*(.+?)\*", r"<em>\1</em>", s)
    # La puntuación que sigue a una URL («…/es/.», «…csv,») no forma parte del enlace.
    s = re.sub(r"(https?://[^\s<]*[^\s<.,;:)])", r'<a href="\1">\1</a>', s)
    return s


def img_data(path: Path) -> str:
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode()


def figure(alt: str, src: str) -> str:
    light = ART / src
    dark = ART / src.replace("-light.png", "-dark.png")
    cap = inline(alt)
    return (f'<figure><img class="fig-dark" src="{img_data(dark)}" alt="{html.escape(alt)}">'
            f'<img class="fig-light" src="{img_data(light)}" alt="{html.escape(alt)}">'
            f"<figcaption>{cap}</figcaption></figure>")


def md_to_html(md: str) -> str:
    out, para, lst = [], [], []
    in_box = False
    box: list[str] = []

    def flush():
        nonlocal para, lst
        if para:
            out.append("<p>" + inline(" ".join(para)) + "</p>")
            para = []
        if lst:
            out.append("<ul>" + "".join(f"<li>{inline(x)}</li>" for x in lst) + "</ul>")
            lst = []

    lines = md.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith(">"):
            flush()
            box = []
            while i < len(lines) and lines[i].startswith(">"):
                box.append(lines[i][1:].lstrip())
                i += 1
            out.append('<aside class="metodo">' + md_to_html("\n".join(box)) + "</aside>")
            continue
        m = re.match(r"!\[(.+?)\]\((.+?)\)", line)
        if m:
            flush()
            out.append(figure(m.group(1), m.group(2)))
        elif line.startswith("# "):
            flush()
            out.append(f"<h1>{inline(line[2:])}</h1>")
        elif line.startswith("## "):
            flush()
            out.append(f"<h2>{inline(line[3:])}</h2>")
        elif line.startswith("### "):
            flush()
            out.append(f"<h3>{inline(line[4:])}</h3>")
        elif line.strip() == "---":
            flush()
            out.append("<hr>")
        elif line.startswith("- "):
            if para:
                flush()
            lst.append(line[2:])
        elif not line.strip():
            flush()
        else:
            para.append(line.strip())
        i += 1
    flush()
    del in_box
    return "\n".join(out)


CSS = """
:root{--bg:#141413;--surface:#1a1a19;--fg:#f0efec;--fg2:#c3c2b7;--accent:#6aa6f0;--rule:#3a3a37;--box:#20201e}
*{box-sizing:border-box}
html{background:var(--bg);color:var(--fg);color-scheme:dark}
body{margin:0;font:18px/1.62 Georgia,"Iowan Old Style","Times New Roman",serif}
main{max-width:46rem;margin:0 auto;padding:3rem 1.25rem 4rem}
h1{font:800 2.5rem/1.12 -apple-system,"Helvetica Neue",Arial,sans-serif;letter-spacing:-.01em;margin:.2rem 0 1rem}
h2{font:700 1.45rem/1.25 -apple-system,"Helvetica Neue",Arial,sans-serif;margin:2.6rem 0 .8rem}
h3{font:700 1.15rem/1.3 -apple-system,"Helvetica Neue",Arial,sans-serif;margin:0 0 .8rem}
main>p:first-of-type{font-size:1.18rem;line-height:1.5;color:var(--fg)}
p em:only-child{color:var(--fg2)}
a{color:var(--accent);word-break:break-all}
hr{border:0;border-top:1px solid var(--rule);margin:2.2rem 0}
figure{margin:2rem -1rem;padding:0}
figure img{width:100%;height:auto;display:block;border-radius:6px}
.fig-light{display:none}
@media (max-width:640px){figure{overflow-x:auto;-webkit-overflow-scrolling:touch}figure img{width:640px;max-width:none}
  figcaption{position:sticky;left:0;max-width:100vw}}
figcaption{font:14px/1.45 -apple-system,"Helvetica Neue",Arial,sans-serif;color:var(--fg2);padding:.5rem 1rem 0}
aside.metodo{background:var(--box);border-left:4px solid var(--accent);padding:1.2rem 1.4rem;margin:2.4rem 0;
  font:15.5px/1.55 -apple-system,"Helvetica Neue",Arial,sans-serif}
aside.metodo p{margin:.6rem 0}
ul{padding-left:1.2rem}
li{margin:.45rem 0;font-size:15.5px;font-family:-apple-system,"Helvetica Neue",Arial,sans-serif}
.pie{font:13px/1.5 -apple-system,"Helvetica Neue",Arial,sans-serif;color:var(--fg2);margin-top:3rem}
@media print{
  @page{size:A4;margin:16mm 16mm 18mm}
  :root{--bg:#fff;--fg:#111;--fg2:#444;--accent:#1c5cab;--rule:#bbb;--box:#f2f4f7}
  html{color-scheme:light}
  body{font-size:10.5pt;line-height:1.5}
  main{max-width:none;padding:0}
  h1{font-size:22pt}
  h2{font-size:14pt;break-after:avoid;margin-top:1.4rem}
  main>p:first-of-type{font-size:11.5pt}
  .fig-dark{display:none}.fig-light{display:block}
  figure{margin:.8rem auto;break-inside:avoid;width:78%}
  figure img{border-radius:0}
  figcaption{font-size:8.5pt;padding:.3rem 0 0}
  aside.metodo{font-size:9pt;break-inside:auto;border-left-width:3px}
  li{font-size:9pt}
  a{color:#1c5cab;text-decoration:none}
}
"""


def build_html(md: str) -> str:
    title = re.search(r"^# (.+)$", md, re.M).group(1)
    body = md_to_html(md)
    return f"""<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="dark light">
<title>{html.escape(title)}</title>
<style>{CSS}</style>
</head>
<body>
<main>
{body}
<p class="pie">Reto de Periodismo de Datos 2026 de la Diputación Foral de Bizkaia, categoría (c) Investigación periodística basada en datos. Datos principales: Open Data Bizkaia.</p>
</main>
</body>
</html>
"""


def selftest() -> None:
    fake = ("En 2025 había 66 explotaciones y 9.999 cabezas, un 12,3 % menos. Las granjas cierran. "
            "Karrantza tiene 47<!--rural.karrantza_dairy_records.2021--> y quedan 3<!--rural.no_existe--> "
            "y 2 sueltas; 78tik 99ra.")
    rows, bad = check_numbers(fake)
    banned = check_banned(fake)
    # 66 (sin etiqueta, ambiguo), 9.999 y 12,3 (sin origen), 47 (etiqueta con otro valor), 3 (id inexistente),
    # 2 (pequeño sin etiqueta), 99 (euskera, sin origen) = 7; «78tik» sin etiqueta = 8
    assert len(bad) == 8, f"el control negativo debía encontrar 8 fallos de cifra, encontró {len(bad)}: {bad}"
    assert banned, "el control negativo debía encontrar «cierran»"
    good = "Karrantza reúne 47<!--rural.karrantza_dairy_records.2025--> explotaciones."
    _, bad_ok = check_numbers(good)
    assert not bad_ok, f"una cifra bien etiquetada no debía fallar: {bad_ok}"
    print(f"selftest OK: {len(bad)} cifras mal trazadas y {len(banned)} frase vetada detectadas en el texto falso; "
          "la cifra bien etiquetada pasa")


def main() -> int:
    selftest()
    if "--selftest" in sys.argv:
        return 0
    md = (ART / "articulo.md").read_text()
    rows, bad = check_numbers(md)
    banned = check_banned(md)
    with open(ART / "trazabilidad.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["linea", "cifra", "tipo", "ids", "contexto"])
        w.writeheader()
        w.writerows(rows)
    body = COMMENT_RE.sub("", re.sub(r"\(fig/[^)]+\)", "", md.split("\n## Fuentes", 1)[0]))
    words = len(re.findall(r"\b[\wáéíóúñüÁÉÍÓÚÑÜ][\wáéíóúñüÁÉÍÓÚÑÜ.,%-]*", body))
    words_nonum = len(re.findall(r"\b[^\W\d_][\wáéíóúñü-]*", body))
    words_total = len(re.findall(r"\S+", md))
    print(f"cifras comprobadas: {len(rows)} ({sum(r['tipo'].startswith('cifra') for r in rows)} con id, {sum(r['tipo'] == 'cifra (etiquetada)' for r in rows)} de ellas etiquetadas)")
    print(f"palabras sin la lista de fuentes: {words} ({words_nonum} sin contar cifras); con todo: {words_total}")
    if bad or banned:
        for b in bad + banned:
            print("FALLO", b)
        return 1
    (ART / "index.html").write_text(build_html(md))
    print(f"index.html: {(ART / 'index.html').stat().st_size // 1024} KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
