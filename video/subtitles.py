"""Write the Basque subtitle file (and a Spanish twin for the reviewer) for the video.

  uv run python video/subtitles.py OUTDIR      # OUTDIR/video.eu.srt and OUTDIR/video.es.srt

Each cue is timed to the life of its text block in video/render.py, written as (scene, local start,
local end) so it moves with the scene table. Figures come from numbers.json through N(), rounded the
same way as on screen. The script fails if a cue holds any other number, if a cue runs faster than
17 characters per second or lasts less than 1.5 s, or if cues overlap.
The Basque text is a draft and needs a native speaker's review before filing.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import EVENTS, N, REGISTERED, value  # noqa: E402
from render import H1_EXACT, START, TOTAL  # noqa: E402

MAX_CPS = 17.0
MIN_DUR = 1.5

# the discount rates are quoted from the events.json labels, not from numbers.json
BAND = [re.search(r"\d+ %", e["label_es"]).group(0) for e in EVENTS if e["kind"] == "range"]
BAND_EU = ["% " + b.split()[0] for b in BAND]


def cues():
    def es(i, d, **k):
        return N(i, "pct", dec=d, sign=True, **k)

    def eu(i, d, **k):
        return N(i, "pct", dec=d, lang="eu", **k)

    def cap(x):
        return x[0].upper() + x[1:]

    r22, t22 = "riders_growth_2022_2025_pct", "trips_matched_growth_2022_2025_pct"
    o23, k23 = "official_riders_growth_2023_2025_pct", "official_km_growth_2023_2025_pct"
    h1 = "riders_h1_growth_2026_vs_2025_pct"
    tr26 = "trips_growth_2025_2026_pct"
    a3_zero = value("a3136_trips_growth_2022_2025_pct") == 0
    rpt = [N(f"riders_per_trip_matched_{y}", "dec", dec=0) for y in (2021, 2025)]
    a31r = [N(f"a31_riders_per_trip_{y}", "dec", dec=0) for y in (2022, 2025)]
    c = [
        ("hook", 0.8, 3.4, f"{N('riders_2025')} viajes en Bizkaibus en 2025",
         f"{N('riders_2025')} bidaia Bizkaibusen 2025ean"),
        ("hook", 3.4, 7.6, f"Son {N('concessions_in_odb_riders')} de las {N('concessions_total')} concesiones. "
         f"Con las {N('concessions_total')}, el total oficial es {N('official_riders_2025')}.",
         f"{N('concessions_total')} emakidetatik {N('concessions_in_odb_riders')} dira. Guztira, "
         f"{N('official_riders_2025')} bidaiari."),
        ("hook", 7.6, 12.0, f"2022-2025: viajes {es(r22, 0)}, expediciones programadas {es(t22, 1)}",
         f"2022-2025: bidaiak {eu(r22, 0)} gehiago, espedizioak {eu(t22, 1)} gehiago"),
        ("title", 0.6, 6.0, "Más viajes, casi las mismas expediciones", "Bidaia gehiago, ia espedizio berberak"),
        ("chart", 0.2, 3.0, "Viajes al mes en Bizkaibus", "Bizkaibuseko bidaiak hilean"),
        ("chart", 3.0, 5.2, f"{cap(N('lowest_month', 'month'))}: {N('lowest_month_riders')} viajes",
         f"{cap(N('lowest_month', 'month', lang='eu'))}: {N('lowest_month_riders')} bidaia"),
        ("chart", 5.2, 10.0, f"Enero y febrero de 2020, antes de la pandemia: {N('riders_janfeb_2020')} viajes",
         f"2020ko urtarrila eta otsaila, pandemia aurretik: {N('riders_janfeb_2020')} bidaia"),
        ("chart", 10.2, 15.0, f"Viajes por año: {N('riders_2020')} en 2020, {N('riders_2021')} en 2021",
         f"Urteko bidaiak: {N('riders_2020')} 2020an, {N('riders_2021')} 2021ean"),
        ("chart", 15.0, 19.6, f"{N('riders_2022')} en 2022 y {N('riders_2023')} en 2023",
         f"{N('riders_2022')} 2022an eta {N('riders_2023')} 2023an"),
        ("chart", 19.6, 22.0, f"{cap(N('bidai_first_month', 'month'))}: llegan los títulos Bidai",
         f"{cap(N('bidai_first_month', 'month', lang='eu'))}: Bidai tituluak"),
        ("chart", 22.0, 26.6, f"Descuento en Barik: {BAND[0]} desde 2022, {BAND[1]} desde julio de 2025",
         f"Barik deskontua: {BAND_EU[0]} 2022tik, {BAND_EU[1]} 2025eko uztailetik"),
        ("chart", 26.6, 29.0, f"2024 frente a 2023: {es('riders_growth_2023_2024_pct', 0)} de viajes",
         f"2023tik 2024ra: {eu('riders_growth_2023_2024_pct', 0)} bidaia gehiago"),
        ("chart", 29.0, 32.0, f"Bidai en 2025: {N('bidai_riders_2025')} viajes "
         f"({N('bidai_share_2025_pct', 'pct', dec=1)} del total)",
         f"Bidai 2025ean: {N('bidai_riders_2025')} bidaia "
         f"({N('bidai_share_2025_pct', 'pct', dec=1, lang='eu')})"),
        ("chart", 32.0, 35.0, f"{N('riders_2024')} viajes en 2024 y {N('riders_2025')} en 2025",
         f"{N('riders_2024')} bidaia 2024an eta {N('riders_2025')} 2025ean"),
        ("chart", 35.6, 38.4, f"{cap(N('record_month', 'month'))}: {N('record_month_riders')} viajes, el récord",
         f"{cap(N('record_month', 'month', lang='eu'))}: {N('record_month_riders')} bidaia, errekorra"),
        ("chart", 39.0, 41.6, "¿Solo la vuelta tras la pandemia? No.", "Pandemiaren ondorengo itzulera soilik? Ez."),
        ("chart", 41.6, 45.2, f"Enero y febrero: {N('riders_janfeb_2020')} viajes en 2020 y "
         f"{N('riders_janfeb_2026')} en 2026",
         f"Urtarrila-otsaila: {N('riders_janfeb_2020')} bidaia 2020an, {N('riders_janfeb_2026')} 2026an"),
        ("chart", 45.2, 47.4, f"Un {N('riders_janfeb_2026_vs_2020_pct', 'pct', dec=0)} más que antes de la pandemia",
         f"Pandemia aurretik baino {eu('riders_janfeb_2026_vs_2020_pct', 0)} gehiago"),
        ("chart", 47.4, 50.0, f"Enero-junio de 2026: {es(h1, 1, exact=H1_EXACT)} sobre 2025",
         f"2026ko urtarrila-ekaina: {eu(h1, 1, exact=H1_EXACT)} gehiago"),
        ("supply", 0.2, 3.0, "¿Y el servicio? Mismo periodo, mismo perímetro",
         "Eta zerbitzua? Aldi bera, eremu bera"),
        ("supply", 3.0, 6.0, f"2022-2025: viajes {es(r22, 0)}, expediciones {es(t22, 1)}",
         f"2022-2025: bidaiak {eu(r22, 0)}, espedizioak {eu(t22, 1)}"),
        ("supply", 6.0, 9.4, f"2023-2025, toda la red: viajeros {es(o23, 0)}, kilómetros {es(k23, 1)}",
         f"2023-2025, sare osoa: bidaiariak {eu(o23, 0)}, kilometroak {eu(k23, 1)}"),
        ("supply", 9.4, 11.6, f"Flota: de {N('fleet_2024_01_01')} a {N('fleet_2025_12_31')} autobuses",
         f"Flota: {N('fleet_2024_01_01')} autobusetik {N('fleet_2025_12_31')}era"),
        ("supply", 11.6, 14.2, "Más autobuses, casi las mismas expediciones",
         "Autobus gehiago, ia espedizio berberak"),
        ("supply", 14.2, 18.4, f"Viajes por expedición programada: {rpt[0]} en 2021, {rpt[1]} en 2025",
         f"Bidaiak espedizioko: {rpt[0]} 2021ean, {rpt[1]} 2025ean"),
        ("supply", 18.4, 22.8, "No es ocupación: no hay datos de aforo, de horas punta ni por parada.",
         "Ez da okupazioa: ez dago edukiera, puntako ordu edo geltokien daturik."),
        ("map", 1.2, 5.0, "Línea A3136: Bilbao – Barakaldo – Santurtzi", "A3136 linea: Bilbo – Barakaldo – Santurtzi"),
        ("map", 5.4, 8.6, f"Viajes, 2022 → 2025: {N('a3136_riders_2022')} → {N('a3136_riders_2025')} "
         f"({es('a3136_riders_growth_2022_2025_pct', 0)})",
         f"Bidaiak: {N('a3136_riders_2022')} → {N('a3136_riders_2025')} "
         f"({eu('a3136_riders_growth_2022_2025_pct', 0)} gehiago)"),
        ("map", 8.6, 11.4, "Expediciones programadas (enero): "
         + ("sin cambios" if a3_zero else es("a3136_trips_growth_2022_2025_pct", 1)),
         "Programatutako espedizioak: " + ("aldaketarik ez" if a3_zero else eu("a3136_trips_growth_2022_2025_pct", 1))),
        ("map", 11.4, 13.6, f"Km recorridos, 2024-2025: {es('a3136_km_growth_2024_2025_pct', 1)}",
         f"Kilometroak, 2024-2025: {eu('a3136_km_growth_2024_2025_pct', 1)}"),
        ("map", 13.6, 19.4, f"{N('a3136_riders_per_trip_2025', 'dec', dec=1)} viajes por expedición programada "
         "en 2025. No es ocupación.",
         f"{N('a3136_riders_per_trip_2025', 'dec', dec=1)} bidaia espedizio bakoitzeko 2025ean. "
         "Ez da okupazioa."),
        ("map", 20.4, 23.4, f"Las líneas A31: {N('a31_lines')} líneas con viajeros",
         f"A31 lineak: bidaiariak dituzten {N('a31_lines')} linea"),
        ("map", 23.4, 26.6, f"2022-2025: viajes {es('a31_riders_growth_2022_2025_pct', 0)}, expediciones "
         f"{es('a31_trips_growth_2022_2025_pct', 1)}",
         f"2022-2025: bidaiak {eu('a31_riders_growth_2022_2025_pct', 0)} gora, espedizioak "
         f"{eu('a31_trips_growth_2022_2025_pct', 1)} behera"),
        ("map", 26.6, 29.8, f"Viajes por expedición programada: de {a31r[0]} a {a31r[1]}",
         f"Bidaiak espedizioko: {a31r[0]}tik {a31r[1]}ra"),
        ("meaning", 0.6, 4.6, "Los viajes crecen mucho más que las expediciones programadas.",
         "Bidaiak programatutako espedizioak baino askoz gehiago hazten dira."),
        ("meaning", 4.6, 9.6, "El salto de 2024 coincide con Bidai; el descuento en Barik ya regía desde 2022.",
         "2024ko jauzia Bidairekin bat dator; Barikeko deskontua 2022tik zegoen."),
        ("meaning", 9.6, 13.2, "No dicen si los autobuses van llenos: no es ocupación.",
         "Ez dute esaten autobusak beteta doazen: ez da okupazioa."),
        ("meaning", 13.2, 16.8, "Ni cuántas personas viajan: cuentan viajes, no personas.",
         "Ezta zenbat pertsonak bidaiatzen duten ere: bidaiak dira."),
        ("meaning", 16.8, 20.2, "Las expediciones son las del horario de enero.",
         "Espedizioak urtarrileko ordutegikoak dira."),
        ("meaning", 20.2, 22.4, "Ni cuánto pesan los descuentos.", "Ezta deskontuen pisua ere."),
        ("meaning", 22.4, 25.6, f"2026: expediciones {es(tr26, 1)}; viajes ene-jun, {es(h1, 1, exact=H1_EXACT)}",
         f"2026: espedizioak {eu(tr26, 1)}; bidaiak (urt-eka) {eu(h1, 1, exact=H1_EXACT)}"),
        ("meaning", 25.6, 29.4, "¿Crecerá la oferta al ritmo de los viajes?", "Eskaintza bidaien erritmoan haziko al da?"),
        ("credits", 0.4, 11.0, "Datos: Open Data Bizkaia. Elaboración: Sergio Fernández Rubio. "
         "Música original sintetizada por código.",
         "Datuak: Open Data Bizkaia. Egilea: Sergio Fernández Rubio. Kodez sintetizatutako jatorrizko musika."),
    ]
    return [(START[sc] + a, START[sc] + b, x, y) for sc, a, b, x, y in c]


def ts(x):
    ms = int(round(x * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def check(cs):
    allowed = {t for s in REGISTERED for t in re.findall(r"\d[\d.,]*\d|\d", s)}
    phrases = [e["label_es"] for e in EVENTS] + BAND + BAND_EU
    bad, slow = [], []
    prev_end = 0
    for n, (a, b, es, eu) in enumerate(cs, 1):
        assert a >= prev_end - 1e-6 and b > a, (a, b, es)
        assert b <= TOTAL, (b, es)
        prev_end = b
        for lang, s in (("es", es), ("eu", eu)):
            cps = len(s) / (b - a)
            if cps > MAX_CPS or b - a < MIN_DUR:
                slow.append((n, lang, round(b - a, 2), round(cps, 1), s))
        for s in (es, eu):
            r = s
            for p in phrases:
                r = r.replace(p, " ")
            r = re.sub(r"\bA\d{2,4}\b|\b20(19|2[0-6])(ko|ean|an|eko|aren|tik|ra)?\b", " ", r)
            for tok in re.findall(r"\d[\d.,]*\d|\d", r):
                if tok not in allowed:
                    bad.append((tok, s))
    for tok, s in bad:
        print("UNTRACED NUMBER", tok, "in", s)
    for n, lang, d, cps, s in slow:
        print(f"TOO FAST cue {n} {lang}: {len(s)} chars in {d} s = {cps} cps (max {MAX_CPS}, min {MIN_DUR} s): {s}")
    if bad or slow:
        sys.exit(1)
    worst = max(len(x) / (b - a) for a, b, es, eu in cs for x in (es, eu))
    print(f"subtitles OK: {len(cs)} cues, fastest {worst:.1f} cps")


def main():
    out = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parent / "build")
    out.mkdir(parents=True, exist_ok=True)
    cs = cues()
    check(cs)
    for lang, k in (("es", 2), ("eu", 3)):
        lines = []
        for n, c in enumerate(cs, 1):
            lines += [str(n), f"{ts(c[0])} --> {ts(c[1])}", c[k], ""]
        (out / f"video.{lang}.srt").write_text("\n".join(lines), encoding="utf-8")
    print(f"{len(cs)} cues -> {out}/video.eu.srt, video.es.srt")


if __name__ == "__main__":
    main()
