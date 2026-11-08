"""Copy the Bizkaibus pipeline outputs the dashboard reads into site/dashboard/data/.

The dashboard has no build step: it reads plain CSV/JSON files over HTTP. This script
is the only bridge between the pipeline (data/derived/bus/) and the site, so the site
never holds a number the pipeline did not write.

    uv run python site/dashboard/tools/sync_data.py          # copy and record sha256
    uv run python site/dashboard/tools/sync_data.py --check  # exit 1 if the site copy drifted
"""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT / "data" / "derived" / "bus"
DST = ROOT / "site" / "dashboard" / "data"

FILES = [
    "numbers.json",
    "events.json",
    "system_year.csv",
    "riders_month.csv",
    "riders_line_month.csv",
    "tickets_month.csv",
    "tickets_year.csv",
    "tickets_year_detail.csv",
    "trips_line_year.csv",
    "lines.csv",
    "groups_year.csv",
    "line_municipios.csv",
    "fleet.csv",
    "irpf_av111_2023.csv",
    "routes.geojson",
    "stops.geojson",
]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    check = "--check" in sys.argv
    missing = [f for f in FILES if not (SRC / f).exists()]
    if missing:
        print(f"missing pipeline outputs (run pipeline/bus/run.py first): {missing}")
        return 1
    DST.mkdir(parents=True, exist_ok=True)
    manifest = {}
    drift = []
    for name in FILES:
        src, dst = SRC / name, DST / name
        digest = sha256(src)
        if check:
            if not dst.exists() or sha256(dst) != digest:
                drift.append(name)
        else:
            shutil.copyfile(src, dst)
            assert sha256(dst) == digest, name
        manifest[name] = {"source": f"data/derived/bus/{name}", "sha256": digest, "bytes": src.stat().st_size}
    if check:
        if drift:
            print(f"site data differs from the pipeline output: {drift}")
            return 1
        print(f"site data matches the pipeline output ({len(FILES)} files)")
        return 0
    (DST / "MANIFEST.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"copied {len(FILES)} files to {DST.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
