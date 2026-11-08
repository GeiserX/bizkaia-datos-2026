# Rural pipeline: «Bizkaia se queda sin leche»

```sh
uv run python pipeline/rural/run.py            # downloads only missing files
uv run python pipeline/rural/run.py --refresh  # downloads everything again
```

It takes about 7 seconds on a laptop once the files are cached (the first run downloads about 33 MB). Steps:

1. `download.py` fetches every raw file from its source into `data/raw/rural/` (git-ignored) and appends one row per file to `data/raw/MANIFEST.tsv`.
2. `negative_controls.py` feeds each trap check a deliberately broken input. If a check stays green on broken input, the run stops.
3. `registry.py`, `births.py`, `pasture.py` and `external.py` compute the figures.
4. The output goes to `data/derived/rural/numbers.json`, plus the chart CSVs listed below.

Every figure a product may quote is an entry in `numbers.json`: `{id, value, unit, label_es, definition, datasets, script, caveat}`. If a number is not in that file, it does not go in a product.

## Inputs

| Source | What | Pinned ids |
|---|---|---|
| ODB `explotaciones-ganaderas` | Registro de explotaciones ganaderas, ejercicio 2021–2025. Each file is named by its extraction date, one year after the ejercicio (`_20221128` … `_20260130`). | `download.REGISTRY` |
| ODB `explotaciones-ganaderas` | Nacimientos de ganado, ejercicio 2023–2025 | `download.BIRTHS` |
| ODB `declaracion-superficies` | Declaración anual de superficies, ejercicio 2021–2025 | `download.SURFACES` |
| External: Gobierno Vasco | Producción y destino de la leche de bovino, by territorio, in thousand litres, 2009–2025. Page: https://www.osakidetza.euskadi.eus/estadistica/produccion-y-destino-de-la-leche-de-ganado-bovino-de-la-c-a-de-euskadi/webosk00-sercon/es/ Files: `https://www.nasdap.net/estadisticas/datos/Bov_producleche_YY.csv` | year |
| External: Eustat | Censo Agrario 1989/1999/2009, cattle by type, table `PX_102141_cca_gan01`: https://www.eustat.eus/bankupx/Resources/PX/Databases/DB/PX_102141_cca_gan01.px | |
| External: INE | Censo Agrario 2020, table 52057 (holdings by livestock type and OTE): https://www.ine.es/jaxi/files/tpx/es/px/52057.px | |

The pipeline calls `package_show` for both CKAN datasets on every run. It fails if a pinned resource id has disappeared, if a resource has been renamed, or if the downloaded byte count differs from the portal's `size`.

External figures carry `rural.ext.*` ids, and their `datasets` entries begin with `EXTERNO:`. Base 1.1 allows them only as a complement.

## De-duplication (registry)

The registry has no farm ID. A farm appears once per *forma de cría* and once per parcel, and every copy carries the farm's full census. One **farm-record** is one distinct value of:

`(codigo, ejercicio, tipo, especie, autoconsumo, capacidad, calificacion, sostenibilidad, sistema, censo, fecha_censo)`

This key drops the municipio name (it duplicates the code), `cap_max` and `forma_cria` (both vary within one farm), and the three parcel fields.

| ejercicio | 2021 | 2022 | 2023 | 2024 | 2025 |
|---|---|---|---|---|---|
| all rows | 10,558 | 10,518 | 10,207 | 10,215 | 10,990 |
| exact duplicate rows | 1,826 | 1,580 | 875 | 425 | 277 |
| dairy-cattle rows (raw) | 85 | 85 | 79 | 69 | 69 |
| dairy-cattle farm-records (key above) | **78** | 80 | 70 | 66 | **66** |
| same, key that also keeps the parcel (upper bound) | 79 | 81 | 78 | 68 | 68 |
| dairy-cattle heads, raw rows | 7,932 | 7,955 | 7,654 | 6,759 | 6,513 |
| dairy-cattle heads, dedup | **7,439** | 7,634 | 7,162 | 6,481 | **6,317** |
| all-cattle heads, raw / dedup | 41,480 / 36,405 | | | | 38,796 / 34,687 |

Known limits of the key:
- Two different farms in one municipio with the same census and the same census date would count as one.
- `CENSO` is the farm's whole bovine census, including young stock. It is not cows in milk. Products write «cabezas», never «vacas».

## Traps handled (each one is an assertion that stops the run)

| Trap | Where | Check |
|---|---|---|
| Header change between files | all ODB CSVs | `read_semicolon_csv`: exact header list, column count on every row |
| File name year ≠ ejercicio | registry, surfaces | the `EJERCICIO` column must hold only the pinned year |
| The 2023 and 2024 births files share one name (`_20250529`) | births | the modal `EJERCICIO` must equal the pinned year, so one extraction cannot fill two year slots |
| Dotted thousands read as decimals | registry `CENSO` | `strict_int`: digits only |
| Decimal comma | surfaces | `decimal_comma`: `^\d+(,\d+)?$`, no dots |
| Dotted thousands in GV CSVs (`41.809` = 41,809) | GV milk | `dotted_int`: the format is checked, never guessed |
| GV layout change in 2013 (row per territory → column per territory) | GV milk | both layouts parsed; the destinations must add up to the total (wide layout), and consumida + comercializada = total and directa + central = comercializada (long layout) |
| Unit | GV milk | the file must say «miles de litros» |
| A farm repeated per forma de cría or parcel | registry | dedup key above; the dedup count must be ≤ the parcel-inclusive key count ≤ the raw rows |
| Births of earlier years registered late | births | only rows with birth year = ejercicio; one row per animal ID (7 duplicate IDs dropped in 2023, 2 in 2024) |
| Registration lag in the newest births file | births | the cattle Q4 birth share must stay within 2 points across years (16.9 / 16.7 / 17.2 %). Sheep fail this test, so no sheep-birth series is produced. |
| Bovine `capacidad` field first appears in ejercicio 2023 | registry | asserted: 0 rows in 2022, more than 0 in 2023 |
| Karrantza must be one code | registry | exactly one code for names starting with KARRANTZA (`022`) |
| Raw file changed after download | everything | `check_manifest`: path + sha256 + bytes must match a row in `MANIFEST.tsv` |
| PX shape | Eustat, INE | dimension names fixed; cell count = product of the dimension sizes; values looked up by label |
| Surfaces labels change (new CAP in 2023, full relabel in 2025) | surfaces | keyword groups; every label and its group is listed in `superficies_labels.csv`; pasture must stay between 20,000 and 40,000 ha |

## Checks: proof that they can fail

`run.py` runs these first. Output of the last run:

```
OK  dotted thousands in CENSO: failed as it should (test: non-integer census value '1.234' (dotted thousands or decimals?))
OK  dotted number in a decimal-comma field: failed as it should (test: unexpected number format '41.809')
OK  decimal in a dotted-thousands field: failed as it should (test: expected dotted-thousands integer, got '41,8')
OK  registry header change: failed as it should (test: header changed.)
OK  duplicate births extraction: failed as it should (nacimientos ej2024 (nacimientos_ej2023_3a88be53.csv): modal EJERCICIO 2023, expected 2024)
OK  registry ejercicio mismatch: failed as it should (registro ej2024 (registro_ej2025_17485c6f.csv): EJERCICIO values ['2025'], expected only 2024 …)
OK  raw file tampered after download: failed as it should (… sha256/bytes differ from MANIFEST.tsv …)
OK  GV milk components do not add up: failed as it should (GV leche 2025 (gv_bad.csv): venta directa 899 + central 40809 != comercializada 42708)
```

The tamper test changes one byte of a real raw file and restores it in a `finally` block.

## Corrections to the red-team figures

The parcel-matching numbers in `docs/research/2026-11-08-redteam.md` counted rows with a blank parcel as one shared key per municipio. A blank dairy key in 2023 then "matched" any blank key in 2025, including meat farms. This pipeline skips blank parcels and parcels numbered 0.

| 2023 → 2025, parcel-matched | red team | this pipeline |
|---|---|---|
| Dairy-cattle parcels lost | 13 | **10** |
| … left the bovine registry | 6 (340 heads) | **3 (148 heads)** |
| … still bovine, relabelled | 7 | **7** (5 beef, 1 mixed, 1 heifer rearing; 703 heads) |
| New dairy-cattle parcels | – | 5 |
| Dairy-sheep parcels lost | 11 | **5** (4 relabelled, 3 of them to meat; 1 left) |
| New dairy-sheep parcels | 9 | 9 (23 → 27 matched dairy-sheep parcels) |

The conclusion holds and gets stronger: most lost dairy records stay on the same parcel under another label. For sheep, the matched dairy parcels rose from 23 to 27. The drop in dairy-sheep records (38 → 27) sits almost entirely at the ejercicio-2023 recording change (37 → 30). Sheep stay relabelling churn only, never closures.

## Outputs (`data/derived/rural/`)

| File | Content |
|---|---|
| `numbers.json` | 172 figures with provenance |
| `registry_series.csv` | raw vs dedup counts and heads per ejercicio: dairy, beef and all cattle, dairy and meat sheep, Karrantza |
| `dairy_cattle_by_municipio.csv` | dairy-cattle farm-records and heads per municipio and ejercicio |
| `dairy_transitions.csv` | parcel-matched transitions 2023→2024, 2024→2025 and 2023→2025, cattle and sheep |
| `recording_change.csv` | blank-parcel rows and `capacidad`/`sistema` coverage per ejercicio |
| `births_summary.csv`, `births_cattle_breeds.csv`, `births_cohort2023_fate.csv` | REGA dairy proxy, Frisona, crossbreed share, native breeds; aggregates only, no REGA codes |
| `superficies_groups.csv`, `superficies_labels.csv` | pasture and other groups, and the label → group map |
| `external_gv_milk_bizkaia.csv`, `external_censo_agrario_bizkaia.csv` | external complements |
| `open_question_hens.csv` | egg-hen census; **open question only**, ids `rural.OPEN_QUESTION.*` |

## Key numbers (last run)

- **Dairy-cattle farm-records: 78 (2021) → 66 (2025), −15.4%.** Heads 7,439 → 6,317, −15.1%. Municipios with dairy cattle: 21 → 15.
- **Karrantza in 2025:** 47 of 66 records (71.2%) and 77.8% of the heads.
- **Contrast:** beef records −5.2% and beef heads −3.0%; all cattle records −6.0% and heads −4.7%; meat-sheep records 1,786 → 1,746; declared pasture 29,549 → 30,782 ha (+4.2%, with label breaks).
- **Recording change in ejercicio 2023:** dairy rows with no parcel went from 77 of 122 (2022) to 13 of 110 (2023). The bovine `capacidad` field went from 0 to 146 rows. The biggest one-year step in dairy records (80 → 70) falls in the same file.
- **REGA births:** farms with ≥10 Frisona calves went 63 → 60 → 53 (−15.9%). Frisona calves 2,576 → 2,176 (−15.5%), while all calves stayed flat (16,888 / 16,511 / 16,797). On the 63 farms of 2023, the crossbred share was 31.0% (2023) and 35.2% (2025). In 2025, 50 of those 63 farms were still above the threshold, 7 had 1–9 Frisona calves, 2 had calves but no Frisona, and 4 had no calves.
- **Native breeds, 2023 → 2025:** Terreña 639 → 795, Monchina 348 → 440, Pirenaica 1,758 → 1,733, Betizu 41 → 42.
- **External (complement):** Bizkaia cow milk went from 65.5 million litres (2009) and 57.7 million (2021) to 44.2 million (2025), −23.5% since 2021. Census holdings with dairy cows: 5,854 (1989), 1,559 (1999), 437 (2009, Eustat) and 157 (2020, INE).
