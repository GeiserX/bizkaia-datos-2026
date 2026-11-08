"""Negative controls: every known trap must make the pipeline stop. Each case feeds a deliberately broken
input (or a real broken copy from the portal) and passes only if a TrapError is raised; the matching
clean input must pass. Run alone with `uv run python pipeline/bus/test_traps.py`; run.py runs it too."""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import fetch
import memoria
import riders
from common import CKAN, RAW, TrapError, count, fetch as download

RESULTS: list[tuple[str, str]] = []


def expect_trap(name: str, fn) -> None:
    try:
        fn()
    except TrapError as e:
        RESULTS.append((name, f"FAILED AS EXPECTED: {str(e)[:140]}"))
        return
    raise SystemExit(f"negative control '{name}' did NOT fail: the check is not live")


def expect_ok(name: str, fn) -> None:
    fn()
    RESULTS.append((name, "passes on clean input"))


def item_for(items, year, m0):
    return next(i for i in items if i["year"] == year and i["m0"] == m0)


def run() -> list[tuple[str, str]]:
    RESULTS.clear()
    items = fetch.riders(False)
    with tempfile.TemporaryDirectory(prefix="bus-traps-") as d:
        return _run(items, Path(d))


def _run(items, tmp: Path) -> list[tuple[str, str]]:

    # 1. dotted thousands: '9.551' is 9,551 riders, never 9.551
    def dotted():
        if count("9.551") != 9551:
            raise SystemExit("count('9.551') is not 9551")
    expect_ok("count('9.551') == 9551", dotted)
    expect_trap("count('1,5') (decimal comma in a count)", lambda: count("1,5"))
    expect_trap("count('9.55') (not a thousands group)", lambda: count("9.55"))

    # 2. the real datastore copy of 2023-T1 stores the dotted cells as decimals (9.551): it must be rejected
    q1 = item_for(items, 2023, 1)
    ds = RAW / "controls" / f"riders_2023_01-03_{q1['resource_id'][:8]}_datastore.json"
    download(ds, CKAN + "datastore_search", "bizkaibus", q1["resource_id"], params={"id": q1["resource_id"], "limit": 5000})
    expect_ok("2023-T1 CSV (dotted thousands) loads", lambda: riders.load_one(q1))
    expect_trap("2023-T1 datastore copy (9.551 as a decimal)", lambda: riders.load_one({**q1, "path": ds, "source": "datastore"}))

    # 3. header change: an unmapped ticket column must stop the run
    q = item_for(items, 2025, 1)
    raw = q["path"].read_bytes().decode("utf-8-sig")
    bad = tmp / "header_change.csv"
    bad.write_text(raw.replace("B70/B70", "B 75/B 75", 1), encoding="utf-8")
    expect_trap("unknown ticket column (header change)", lambda: riders.load_one({**q, "path": bad}))

    # 4. a ticket cell that no longer adds up to TOTAL
    lines = raw.splitlines()
    cells = lines[1].split(";")
    cells[4] = str(int(cells[4]) + 1)
    bad2 = tmp / "total_mismatch.csv"
    bad2.write_text("\n".join([lines[0], ";".join(cells)] + lines[2:]) + "\n", encoding="utf-8")
    expect_trap("ticket columns != TOTAL", lambda: riders.load_one({**q, "path": bad2}))

    # 5. the same quarter published twice (duplicate extraction under another resource id)
    dup = {**q, "resource_id": "duplicate-extraction"}
    expect_trap("same months in two resources", lambda: riders.load([q, dup]))

    # 6. a file whose months do not match its title
    expect_trap("months differ from the resource title", lambda: riders.load_one({**q, "m0": 4, "m1": 6}))

    # 7. memoria: a per-line row lost (e.g. to a line wrap) must break the TOTAL check
    t = memoria.text(fetch.memorias(False)[2025])
    expect_ok("memoria 2025 km table adds up", lambda: memoria.per_line(t, 2025, "km"))
    broken = "\n".join(l for l in t.splitlines() if not l.strip().startswith("A3136"))
    expect_trap("memoria row dropped", lambda: memoria.per_line(broken, 2025, "km"))
    return RESULTS


if __name__ == "__main__":
    for name, res in run():
        print(f"- {name}: {res}")
    sys.exit(0)
