"""One command for the whole Bizkaibus pipeline: `uv run python pipeline/bus/run.py [--refresh]`.

1. fetch: download every raw input from its source (cached in data/raw/bus/, logged in data/raw/MANIFEST.tsv);
   --refresh downloads again.
2. negative controls (test_traps.py): each known trap is fed a broken input and must stop the run.
3. build: chart tables in data/derived/bus/ and numbers.json, with every check as a hard assertion.
"""
from __future__ import annotations

import json
import math
import sys

import build
import fetch
import test_traps
from common import DERIVED, check


def main() -> None:
    refresh = "--refresh" in sys.argv
    inp = fetch.main(refresh)
    totals = fetch.datastore_totals([i["resource_id"] for i in inp["riders"]])
    print("negative controls:")
    for name, res in test_traps.run():
        print(f"  - {name}: {res}")
    N = build.build(inp, totals)
    out = DERIVED / "numbers.json"
    N.dump(out)
    items = json.loads(out.read_text(encoding="utf-8"))
    req = {"id", "value", "unit", "label_es", "definition", "datasets", "script", "caveat"}
    for it in items:
        check(set(it) == req, f"numbers.json entry {it.get('id')} has fields {sorted(it)}")
        check(it["datasets"] and it["label_es"], f"numbers.json entry {it['id']} lacks datasets or label")
        v = it["value"]
        check(isinstance(v, str) or (v is not None and math.isfinite(v)), f"numbers.json {it['id']} value {v!r}")
    print(f"\n{len(items)} numbers -> {out.relative_to(DERIVED.parents[2])}")
    for k in ["riders_2022", "riders_2025", "riders_growth_2022_2025_pct", "trips_programmed_2022", "trips_programmed_2025",
              "trips_growth_2022_2025_pct", "riders_per_trip_matched_2021", "riders_per_trip_matched_2025",
              "official_riders_2025", "coverage_odb_vs_official_2025_pct", "official_km_growth_2023_2025_pct",
              "fleet_2024_01_01", "fleet_2025_12_31", "a31_riders_growth_2022_2025_pct", "a31_trips_growth_2022_2025_pct",
              "a3136_riders_per_trip_2025", "riders_janfeb_2026_vs_2020_pct", "riders_h1_growth_2026_vs_2025_pct",
              "irpf_base_per_return_2023_sestao", "irpf_base_per_return_2023_getxo"]:
        print(f"  {k} = {N[k]}")


if __name__ == "__main__":
    main()
