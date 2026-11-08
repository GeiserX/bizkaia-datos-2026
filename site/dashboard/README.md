# Dashboard: «Más viajes, casi el mismo horario»

Entry (a) of the Reto de Periodismo de Datos 2026. It is a static page with no build step. It is made of `index.html`, `styles.css`, `i18n.js`, `app.js`, D3 in `vendor/` (see [vendor/README.md](vendor/README.md)), and the pipeline tables in `data/`.

## Run it

```sh
uv run python site/dashboard/tools/sync_data.py      # copy data/derived/bus/ into site/dashboard/data/
python3 -m http.server 8765 --bind 127.0.0.1 --directory site/dashboard
open http://127.0.0.1:8765/
```

It needs a static server because the page fetches its CSV and JSON files, and browsers block those fetches from `file://`. Any static host works: copy the `site/dashboard/` folder as it is.

## Where the numbers come from

- **Text figures.** Every figure in the text is a button made from a `numbers.json` entry (`{id|format}` in `i18n.js`). Clicking it shows that entry's definition, dataset, caveat and script. An unknown id stops the page with an error.
- **Charts, the line card and the table.** These read the pipeline CSVs as they are. The only arithmetic in the browser is the 2022 = 100 index of the first chart and the stacking of the ticket chart. The scatter also nudges overlapping bubbles sideways so each can be seen; that moves positions only, never a value. The line card's rank sentence reads `rank_rpt_2025`, `rank_rpt_2025_of` and `riders_growth_beats_pct`, which the pipeline writes into `lines.csv`.
- **Data copy.** `data/` is a byte-for-byte copy of `data/derived/bus/`, made by [tools/sync_data.py](tools/sync_data.py). `sync_data.py --check` exits 1 if the two have drifted, and `data/MANIFEST.json` records the sha256 of each file.

## Test

```sh
node site/dashboard/tools/test_dashboard.mjs http://127.0.0.1:8765/ entregas/a-dashboard/screens
```

The script uses Playwright from `node_modules` in the repo root (`npm install playwright`), or from `PLAYWRIGHT_DIR` if that is set. It runs headless Chromium with a dark colour scheme, at 1440 px and 390 px wide. It checks that:
- the page loads with no errors and makes no request outside the local server;
- every text figure exists in `numbers.json`;
- no digit appears outside a `numbers.json` button or a pipeline-table element. A positive control first plants "123" and confirms the check catches it.

It also drives the search, the year slider and playback, the map's two colour modes, the heatmap click, the ticket modes, month playback, the source popover (opened from the keyboard), the table sort, the Basque toggle and the phone layout, and it saves screenshots. Section screenshots unstick the header and park the pointer first, so neither paints over the content. The phone check compares the page width against 390 px itself: a too-wide element makes a phone widen its layout viewport, so `scrollWidth - innerWidth` alone stays at 0 and cannot catch it.

## Publishing

Set `REPO` (the repository home) and `REPO_BLOB` (the file URL prefix, for example `https://github.com/<owner>/<repo>/blob/main/`) at the top of `app.js` once the public repository exists. The source popover then links each figure's script, and the footer shows the repository link. While they are empty, the script stays plain text and the footer line stays hidden.

## Accessibility

- A skip link comes first in the tab order.
- Every control is a native button, input or select. The search is an ARIA combobox that works with the arrow keys, Enter and Escape.
- The source popover returns focus to the figure when it closes with Escape.
- The table is the keyboard and screen-reader alternative to the map and the scatter.
- The page honours `prefers-reduced-motion`.
- The colours are the validated reference palette in its dark steps. Categorical identity always comes with a legend or a direct label.
