"""Shared helpers for the rural (dairy) pipeline: paths, downloads, manifest, strict parsers, numbers."""
from __future__ import annotations

import csv
import datetime as dt
import fcntl
import hashlib
import io
import json
import re
import subprocess
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "rural"
OUT = ROOT / "data" / "derived" / "rural"
MANIFEST = ROOT / "data" / "raw" / "MANIFEST.tsv"
MANIFEST_HEADER = ["path", "dataset_id", "resource_id", "url", "downloaded_utc", "sha256", "bytes"]
CKAN = "https://www.opendatabizkaia.eus/es/api/3/action/"


class TrapError(AssertionError):
    """A known data trap was hit. The pipeline stops instead of producing a wrong number."""


def check(cond: bool, msg: str) -> None:
    if not cond:
        raise TrapError(msg)


# ---------------------------------------------------------------- downloads

def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def http_get(url: str, tries: int = 5, timeout: int = 180) -> bytes:
    """GET with retries; falls back to curl. The CKAN host answers 'Empty reply' now and then,
    and its WAF rejects some User-Agents, so we send the library defaults."""
    last = None
    for i in range(tries):
        try:
            r = requests.get(url, timeout=timeout)
            if r.status_code == 200 and b"Request Rejected" not in r.content[:400]:
                return r.content
            last = f"HTTP {r.status_code}"
        except requests.RequestException as e:  # noqa: PERF203
            last = repr(e)
        try:
            p = subprocess.run(["curl", "-sfL", "--max-time", str(timeout), url], capture_output=True, timeout=timeout + 10)
            if p.returncode == 0 and p.stdout and b"Request Rejected" not in p.stdout[:400]:
                return p.stdout
            last = f"curl exit {p.returncode}"
        except subprocess.TimeoutExpired:
            last = "curl timeout"
        time.sleep(5 * (i + 1))
    raise RuntimeError(f"download failed after {tries} tries: {url} ({last})")


def manifest_rows() -> list[dict]:
    if not MANIFEST.exists():
        return []
    with MANIFEST.open(encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def record(path: Path, dataset_id: str, resource_id: str, url: str, content: bytes) -> None:
    """Append one row to data/raw/MANIFEST.tsv unless the same path+sha is already there.
    Uses an exclusive lock: the bus lane appends to the same file."""
    rel = str(path.relative_to(ROOT))
    digest = sha256(content)
    with MANIFEST.open("a+", encoding="utf-8") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        f.seek(0)
        text = f.read()
        if not text.strip():
            f.write("\t".join(MANIFEST_HEADER) + "\n")
        elif any(line.split("\t")[0] == rel and line.split("\t")[5] == digest
                 for line in text.splitlines()[1:] if line.count("\t") >= 6):
            return
        row = [rel, dataset_id, resource_id, url,
               dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), digest, str(len(content))]
        f.write("\t".join(row) + "\n")
        fcntl.flock(f, fcntl.LOCK_UN)


def fetch(rel: str, url: str, dataset_id: str, resource_id: str = "", refresh: bool = False,
          ) -> Path:
    """Download url to data/raw/rural/<rel> once (or again with refresh) and record it."""
    path = RAW / rel
    if path.exists() and not refresh:
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    content = http_get(url)
    path.write_bytes(content)
    record(path, dataset_id, resource_id, url, content)
    return path


def check_manifest(path: Path) -> None:
    """Every raw file we read must match a manifest row (path + sha256 + bytes)."""
    rel = str(path.relative_to(ROOT))
    b = path.read_bytes()
    rows = [r for r in manifest_rows() if r["path"] == rel]
    check(bool(rows), f"{rel}: no MANIFEST.tsv row; delete the file and re-run to download it")
    check(any(r["sha256"] == sha256(b) and int(r["bytes"]) == len(b) for r in rows),
          f"{rel}: sha256/bytes differ from MANIFEST.tsv (file changed after download)")


# ---------------------------------------------------------------- strict parsing

INT_RE = re.compile(r"^\d+$")
DEC_COMMA_RE = re.compile(r"^\d+(,\d+)?$")
DOTTED_RE = re.compile(r"^-?\d{1,3}(\.\d{3})+$|^-?\d{1,3}$")


def strict_int(s: str, where: str) -> int:
    """Plain integer field (registry CENSO). A dot or comma means a format change: fail."""
    s = s.strip()
    if s == "":
        return 0
    check(bool(INT_RE.match(s)), f"{where}: non-integer census value {s!r} (dotted thousands or decimals?)")
    return int(s)


def decimal_comma(s: str, where: str) -> float:
    """Spanish decimal comma with no thousands separator (superficies: '0,270000')."""
    s = s.strip()
    if s == "":
        return 0.0
    check(bool(DEC_COMMA_RE.match(s)), f"{where}: unexpected number format {s!r}")
    return float(s.replace(",", "."))


def dotted_int(s: str, where: str) -> int | None:
    """Integer written with '.' as thousands separator (Gobierno Vasco CSVs: '41.809').
    A plain float() would read '41.809' as 41.8, so the format is checked, never guessed."""
    s = s.strip().replace('"', "")
    if s in ("", "-"):
        return None
    check(bool(DOTTED_RE.match(s)), f"{where}: expected dotted-thousands integer, got {s!r}")
    return int(s.replace(".", ""))


def read_semicolon_csv(path: Path, expected_header: list[str], where: str) -> list[list[str]]:
    """Read an ODB ';' CSV (UTF-8 with BOM) as strings, check the header exactly, drop blank rows."""
    text = path.read_bytes().decode("utf-8-sig")
    rows = list(csv.reader(io.StringIO(text, newline=""), delimiter=";"))
    header = [h.strip() for h in rows[0]]
    check(header == expected_header, f"{where}: header changed.\n  got      {header}\n  expected {expected_header}")
    body = [r for r in rows[1:] if any(c.strip() for c in r)]
    bad = [i for i, r in enumerate(body) if len(r) != len(expected_header)]
    check(not bad, f"{where}: {len(bad)} rows with a wrong column count (first at data row {bad[:1]})")
    return body


def code3(s: str) -> str:
    """'="022"' -> '022'."""
    return s.replace("=", "").replace('"', "").strip().zfill(3)


# ---------------------------------------------------------------- numbers

class Numbers:
    def __init__(self) -> None:
        self.items: list[dict] = []

    def add(self, id: str, value, unit: str, label_es: str, definition: str, datasets: list[str],
            script: str, caveat: str = "") -> None:
        check(not any(x["id"] == id for x in self.items), f"duplicate number id {id}")
        check(value is not None, f"number {id} is None")
        self.items.append({"id": id, "value": value, "unit": unit, "label_es": label_es,
                           "definition": definition, "datasets": datasets, "script": script,
                           "caveat": caveat})


def pct(a: float, b: float) -> float:
    return round(100.0 * (b - a) / a, 1)


def write_csv(name: str, rows: list[dict]) -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    p = OUT / name
    with p.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    return p
