"""One command for the whole dairy pipeline:  uv run python pipeline/rural/run.py [--refresh]

download (only missing files, or all with --refresh) -> negative controls -> registry -> births ->
pasture -> external complements -> data/derived/rural/numbers.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import births  # noqa: E402
import download  # noqa: E402
import external  # noqa: E402
import negative_controls  # noqa: E402
import pasture  # noqa: E402
import registry  # noqa: E402
from common import OUT, Numbers, check  # noqa: E402


def main() -> None:
    paths = download.run(refresh="--refresh" in sys.argv)
    for line in negative_controls.run(paths):
        print(line)
    N = Numbers()
    reg = registry.run(paths["registry"], {y: v[0] for y, v in download.REGISTRY.items()}, N)
    births.run(paths["births"], {y: v[0] for y, v in download.BIRTHS.items()}, reg["karrantza_code"], N)
    pasture.run(paths["surfaces"], {y: v[0] for y, v in download.SURFACES.items()}, N)
    external.run(paths["gv_milk"], paths["eustat_censo"], paths["ine_censo"], N)

    ids = [x["id"] for x in N.items]
    check(len(ids) == len(set(ids)), "duplicate number ids")
    for x in N.items:
        check(x["datasets"] and x["script"].startswith("pipeline/rural/"), f"{x['id']}: missing provenance")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "numbers.json").write_text(json.dumps(N.items, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {len(N.items)} numbers to {OUT / 'numbers.json'}")
    key = ["rural.dairy_cattle_records.2021", "rural.dairy_cattle_records.2025", "rural.dairy_cattle_heads.2021",
           "rural.dairy_cattle_heads.2025", "rural.karrantza_share_records.2025", "rural.karrantza_share_heads.2025",
           "rural.beef_cattle_records.change_2021_2025_pct", "rural.pasture_ha.change_2021_2025_pct",
           "rural.births.dairy_proxy_farms.2023", "rural.births.dairy_proxy_farms.2025"]
    by = {x["id"]: x for x in N.items}
    for k in key:
        print(f"  {k} = {by[k]['value']} {by[k]['unit']}")


if __name__ == "__main__":
    main()
