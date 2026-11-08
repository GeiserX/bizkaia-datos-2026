# Bizkaibus pipeline

Riders per line and month (2020-01 to 2026-06), ticket mix, programmed trips per line and year (2021-2026), riders per programmed trip on matched lines, km actually driven per line (2024, 2025), fleet, line → municipalities, a route map layer, and the IRPF context figure. Every figure a product may quote is in `data/derived/bus/numbers.json`.

## Run

```sh
uv run python pipeline/bus/run.py            # uses cached raw files when present
uv run python pipeline/bus/run.py --refresh  # downloads everything again from the source
```

It takes about 30 s on a laptop with a cold cache, under 10 s warm. It needs `pdftotext` (poppler, `brew install poppler`) to read the memoria PDFs. No Python dependency beyond the repo's `pyproject.toml`.

Steps, all in `run.py`:
1. `fetch.py` downloads every input from its source into `data/raw/bus/` (gitignored) and appends one row per download to `data/raw/MANIFEST.tsv` (path, dataset, resource, URL, UTC time, sha256, bytes). The resources are found through `package_show`, by title, so a new quarter is picked up by itself.
2. `test_traps.py` runs the negative controls (see Checks). If any trap check fails to fire, the run stops.
3. `build.py` writes the tables and `numbers.json`. Every check is a hard assertion (`common.TrapError`): a failed check stops the run, nothing is written half-right.

## Inputs

| Tag in `numbers.json` | Source | What we use |
|---|---|---|
| `ODB:bizkaibus#personas-viajeras-por-tipo-de-titulo` | https://www.opendatabizkaia.eus/es/dataset/bizkaibus, the 20 "Personas viajeras por tipo de título" resources | Viajes (validations) per line, month and ticket. 2020-2022 by half-year, 2023-2026 by quarter, up to 2026-T2. |
| `ODB:bizkaibus-expediciones-refuerzos#programadas+refuerzos` | https://www.opendatabizkaia.eus/es/dataset/bizkaibus-expediciones-refuerzos, "Expediciones planificadas" and "Refuerzos planificados" 2021-2026 | Programmed trips per line and year. |
| `ODB:informacion-geografica-de-rutas-y-paradas-de-bizkaibus` | https://www.opendatabizkaia.eus/es/dataset/informacion-geografica-de-rutas-y-paradas-de-bizkaibus; its WFS/ZIP resources point at https://geo.bizkaia.eus/arcgisserverinspire/rest/services/Garraioa_Transporte/Bizkaibus/MapServer, queried as GeoJSON in WGS84 | Layer 0 stops (municipio, routes calling there), layers 2 and 3 main route out and back, simplified by the server (0.0003°, about 25-30 m). |
| `ODB:memoria-anual-hacienda-foral-irpf#AV111-2023` | https://www.opendatabizkaia.eus/es/dataset/memoria-anual-hacienda-foral-irpf, resource `DFBMemoria_IRPF_AV111_20260415.csv` | Taxable base and returns by municipio, ejercicio 2023. |
| `DFB:memoria-bizkaibus-2024`, `DFB:memoria-bizkaibus-2025` | https://www.bizkaia.eus/documents/d/bizkaibus/05-memoria-2024_c and https://www.bizkaia.eus/documents/d/bizkaibus/05-memoria-2025_c | Official riders and km per concession (2023-2025) and per line (2024, 2025), fleet counts. Complementary source, not ODB. |
| `DFB:acuerdos-descuentos-barik-bizkaibus` | The DFB, Bizkaibus and press sources listed in `events.json` | Dates and size of the Barik discount on Bizkaibus Creditrans and Gizatrans (50 % from 1 Sep 2022 to 30 Jun 2025, 40 % from 1 Jul 2025 to 31 Dec 2026). Context for the charts only, not ODB. |
| (documentation) | https://gardentasuna.bizkaia.eus/documents/d/gardentasuna/open-data-bizkaia-glosario-bizkaibus | Meaning of each ticket column. Saved to `data/raw/bus/memoria/glosario_bizkaibus.pdf`. |

The "Expediciones realizadas" and "Refuerzos realizados" files are never downloaded. They hold the same per-day timetable multiplied by the days elapsed, not trips that ran.

## Outputs (`data/derived/bus/`)

| File | Content |
|---|---|
| `numbers.json` | List of `{id, value, unit, label_es, definition, datasets, script, caveat}`: 98 figures. |
| `riders_month.csv` | System riders per month, with one column per ticket family, `bidai_launch` (2024-01) and `barik_50pct_discount` (months 2022-09 to 2025-06 under the 50 % discount on Barik Creditrans and Gizatrans, 1 Sep 2022 to 30 Jun 2025. From 1 Jul 2025 the discount is 40 %, extended to 31 Dec 2026: see `events.json`). |
| `riders_line_month.csv` | Tidy: year, month, line, name, riders. |
| `tickets_month.csv`, `tickets_year.csv`, `tickets_year_detail.csv` | Ticket mix by family (month, year with share) and by raw column. 2026 is January-June only (`months` column). |
| `events.json` | The Bidai launch and the Barik discounts (50 % from 1 Sep 2022 to 30 Jun 2025, renewed several times without a break; 40 % from 1 Jul 2025 to 31 Dec 2026), with press and DFB sources, for chart annotations. |
| `trips_line_year.csv` | Programmed trips per line and year: regular, refuerzos, total, `has_riders` (the line has ODB riders that year). |
| `system_year.csv` | Per year 2021-2025: ODB riders, trips on all lines and on matched lines, riders per trip (matched), official riders and km, coverage. |
| `lines.csv` | One row per line: group, name, concession, riders 2020-2025 and H1 2025/2026, trips 2021-2026, riders per trip 2021-2025 (only where the line has ODB riders), km and memoria riders 2024/2025, growth rates, municipios served, and where the line stands: `rank_rpt_2025` (1 = most riders per programmed trip, out of `rank_rpt_2025_of`) and `riders_growth_beats_pct` (share of the compared lines whose riders grew less, 2022-2025). |
| `groups_year.csv` | Per line-code group (A31, A35...) and year, matched lines only: riders, trips, riders per trip, km 2024/2025. |
| `line_municipios.csv` | Line × municipio with the number of stops (stops outside Bizkaia keep their province). |
| `routes.geojson` | 210 main-route features (105 lines × 2 directions), WGS84, 5 decimals, with riders 2025, growth, riders per trip and km 2025 as properties. 370 KB. |
| `stops.geojson` | 2,378 stops with municipio and the lines calling there. |
| `fleet.csv` | Fleet counts from the memorias. |
| `irpf_av111_2023.csv` | Base per return by municipio, 2023. |

## Definitions

- **Viaje (rider).** One validation when boarding, per the glossary ("Nº de viajes realizados utilizando..."). A transfer counts twice. It is not a person.
- **Riders per programmed trip.** ODB riders ÷ (regular + refuerzo programmed trips) of the same lines. It is not occupancy: there is no capacity, peak-hour or per-stop data, and the denominator is the January timetable, not trips run.
- **Matched lines.** Lines with riders > 0 in ODB that year. The 11 lines of the Uribe-Kosta y Margen Izquierda-UPV concession have programmed trips but no ODB riders; they are left out of both sides of the ratio. On all lines the ratio would be wrong (15.3 instead of 17.2 in 2021).
- **Group.** The first three characters of the line code (A31, A35...). A31 is a group of line codes serving Barakaldo, Bilbao, Sestao, Portugalete, Santurtzi and Trapagaran. Never call it "Margen Izquierda".
- **Realised service.** Only the memoria km (2023-2025 in total, 2024-2025 per line).

## Cleaning traps handled

1. **Dotted thousands.** The 2023-T1 riders CSV writes 22 cells as `9.551`. `common.count()` reads an integer or a dotted-thousands integer and rejects anything else. A plain `float()` would drop 2023 to 26.30M.
2. **The datastore copy is worse.** The CKAN datastore of that same 2023-T1 resource stores those cells as decimals (`9.551` numeric), so a `datastore_search` user loses them silently. We read the CSV, and the negative control proves the datastore copy is rejected.
3. **2026-T1 has no download URL.** It is read from `datastore_search` (282 rows; the run checks `total == len(records)`). Its values are all integers, which `count()` enforces.
4. **Headers change three times.** Bilingual `EUS/ES` headers with spaces (2020-2025), `B 50` vs `B50`, new columns (B50/B70/BORO from 2024-01, BAT, BAT Berezi and a second companion column from 2024-07, MUGI from 2026-01), underscored names in 2026, and no `TOTAL` column from 2026. `riders.canon()` maps them to one name; an unknown column stops the run.
5. **TOTAL.** Where the file has it (2020-2025), the ticket columns must add up to it on every row. From 2026 riders are the sum of the ticket columns.
6. **Encoding.** UTF-8 with and without BOM; Latin-1 fallback.
7. **Months.** Each file must hold exactly the months its title names (`2026` uses `04` not `4`); no month may come from two resources; no line-month may repeat; no month may be missing from 2020-01 to the last one.
8. **Stale CSV snapshots.** Each riders CSV must have as many rows as its datastore table.
9. **Ghost line A3521** (Bilbao-Hospital Santa Marina): in the riders files every month, with 0 riders from 2021 to 2025, absent from the 2026 files and from the trips files. The run checks it is the only such line. ODB therefore lists 95 lines but 94 carry riders.
10. **Trips files.** `TOTAL EXPEDICIONES = días × expediciones al día` and `expediciones al día = idas + vueltas` on every row where those columns exist (they are gone in 2026); one row per line × season × day type; a line's days can never add up to more than the year (weekday and school lines add up to less).
11. **Memoria PDFs.** `pdftotext -layout`. Line rows can have no thousands dots (`371500`), some tables carry an "Otros" row with no line code, concession names wrap over two or three lines, and pages break inside tables. Every per-concession table is re-added and must equal its printed TOTAL and the comparativa table.
12. **IRPF AV111.** Municipio codes are written as `="48001"`; one `OTROS` row with code `NULL`; decimal commas.
13. **Stops layer paging.** 2,378 stops, server page 2,000: paged by 1,000 with `resultOffset`, then checked for count and duplicate IDs.

## Checks

Hard assertions in the build (each one stops the run):
- ODB riders equal the memoria's per-line riders exactly on all 94 lines in 2025. 2024 is not asserted: 46 of 94 lines differ, all but three by under 100 riders; A3932 is 15,545 above the memoria, A3247 538 below, A3923 518 below (`memoria_vs_odb_max_abs_diff_2024`). In total ODB 2024 is 13,579 riders above the memoria total minus Uribe.
- For 2023, 2024 and 2025, ODB riders are within 0.1% of the memoria total minus the Uribe-Kosta concession (gaps: −215, +13,579, −726). This is the check that the dotted-thousands trap would break (−670k).
- The lines with programmed trips but no ODB riders are exactly the 11 Uribe-Kosta lines in every year 2021-2025, and every line with riders has programmed trips.
- The route layer, the stop layer and the 2026 timetable list the same 105 lines.
- The first month with Bidai riders is 2024-01.
- Fleet: 338 on 1 Jan 2024, 369 on 31 Dec 2025.
- AV111: Sestao 20,389 € and Getxo 42,814 € per return.
- `numbers.json`: every entry has all fields, a dataset and a finite value.

Negative controls (`test_traps.py`, run by `run.py`; output of the last run):

```
- count('9.551') == 9551: passes on clean input
- count('1,5') (decimal comma in a count): FAILED AS EXPECTED: count cell '1,5' is not an integer or a dotted-thousands integer
- count('9.55') (not a thousands group): FAILED AS EXPECTED: count cell '9.55' is not an integer or a dotted-thousands integer
- 2023-T1 CSV (dotted thousands) loads: passes on clean input
- 2023-T1 datastore copy (9.551 as a decimal): FAILED AS EXPECTED: non-integer count 4.581
- unknown ticket column (header change): FAILED AS EXPECTED: header_change.csv: unknown riders column 'B 75/B 75' -> 'B_75' (header change? map it in riders.TICKETS)
- ticket columns != TOTAL: FAILED AS EXPECTED: total_mismatch.csv row 2 A2610 2025-1: ticket columns sum 9779 != TOTAL 9778 (number format trap?)
- same months in two resources: FAILED AS EXPECTED: a month appears in two resources: [(2025, 1), (2025, 2), (2025, 3)]
- months differ from the resource title: FAILED AS EXPECTED: riders_2025_01-03_cccc4657.csv: months [1, 2, 3] but title says [4, 5, 6]
- memoria 2025 km table adds up: passes on clean input
- memoria row dropped: FAILED AS EXPECTED: memoria 2025 km Ezkerraldea-Meatzaldea: rows add to 5992758.14 but TOTAL says 6685735.22
```

The broken inputs are written to a temporary directory and deleted; the real datastore copy of 2023-T1 is kept in `data/raw/bus/controls/`.

## What the data cannot say

- ODB riders cover 5 of 6 concessions, 90.2-91.0% of the official total. Records are records of those 5.
- No 2019 data: January-February 2020 is the only pre-pandemic base.
- Programmed trips start in 2021, so a COVID-era cut never restored can be neither seen nor ruled out.
- Riders per trip is not occupancy, and the IRPF figures compare municipios, not riders.
- No "realised trips" series and no "lines that were cut" ranking: the data behind both does not hold.
