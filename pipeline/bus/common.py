"""Shared helpers for the Bizkaibus pipeline: paths, downloads with a manifest, strict number parsing,
and the registry that becomes data/derived/bus/numbers.json."""
from __future__ import annotations

import csv
import datetime as dt
import hashlib
import io
import json
import re
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "bus"
DERIVED = ROOT / "data" / "derived" / "bus"
MANIFEST = ROOT / "data" / "raw" / "MANIFEST.tsv"
CKAN = "https://www.opendatabizkaia.eus/es/api/3/action/"
MANIFEST_HEADER = ["path", "dataset_id", "resource_id", "url", "downloaded_utc", "sha256", "bytes"]


class TrapError(AssertionError):
    """A known data trap was hit. The pipeline stops instead of producing a wrong number."""


def check(cond: bool, msg: str) -> None:
    if not cond:
        raise TrapError(msg)


# ---------------------------------------------------------------- downloads

def http_get(url: str, params: dict | None = None, tries: int = 5, timeout: int = 120) -> bytes:
    """GET with retries. The CKAN host answers 'Empty reply' / 'Remote end closed' now and then."""
    last = None
    for i in range(tries):
        try:
            r = requests.get(url, params=params, timeout=timeout,
                             headers={"User-Agent": "bizkaia-datos-2026 pipeline (requests)"})
            r.raise_for_status()
            check(len(r.content) > 0, f"empty body from {url}")
            return r.content
        except Exception as e:  # noqa: BLE001 - retry any transport error
            last = e
            time.sleep(3 * (i + 1))
    raise RuntimeError(f"download failed after {tries} tries: {url} ({last})")


def ckan(action: str, **params) -> dict:
    body = json.loads(http_get(CKAN + action, params=params))
    check(body.get("success") is True, f"CKAN {action} failed: {str(body)[:300]}")
    return body["result"]


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _manifest_rows() -> list[dict]:
    if not MANIFEST.exists():
        return []
    with MANIFEST.open(encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def record(path: Path, dataset_id: str, resource_id: str, url: str, content: bytes) -> None:
    """Append one row to data/raw/MANIFEST.tsv unless the same path+sha is already there."""
    rel = str(path.relative_to(ROOT))
    digest = sha256(content)
    if any(r["path"] == rel and r["sha256"] == digest for r in _manifest_rows()):
        return
    if not MANIFEST.exists() or MANIFEST.stat().st_size == 0:
        MANIFEST.write_text("\t".join(MANIFEST_HEADER) + "\n", encoding="utf-8")
    row = [rel, dataset_id, resource_id, url,
           dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), digest, str(len(content))]
    with MANIFEST.open("a", encoding="utf-8") as f:
        f.write("\t".join(row) + "\n")


def fetch(path: Path, url: str, dataset_id: str, resource_id: str = "", params: dict | None = None,
          refresh: bool = False) -> Path:
    """Download url to path (once, unless refresh) and log it in the manifest."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.stat().st_size > 0 and not refresh:
        return path
    content = http_get(url, params=params)
    path.write_bytes(content)
    full = requests.Request("GET", url, params=params).prepare().url
    record(path, dataset_id, resource_id, full, content)
    return path


def write_bytes_logged(path: Path, content: bytes, url: str, dataset_id: str, resource_id: str = "") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    record(path, dataset_id, resource_id, url, content)
    return path


# ---------------------------------------------------------------- parsing

def decode(raw: bytes) -> str:
    """Files are UTF-8 (with or without BOM) or Latin-1. Never guess silently: say which."""
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("latin-1")


def read_semicolon(raw: bytes) -> tuple[list[str], list[list[str]]]:
    rows = list(csv.reader(io.StringIO(decode(raw)), delimiter=";"))
    hdr, body = rows[0], [r for r in rows[1:] if r and any(c.strip() for c in r)]
    return hdr, body


_INT = re.compile(r"^-?\d+$")
_DOTTED = re.compile(r"^-?\d{1,3}(\.\d{3})+$")


def count(x) -> int:
    """Parse a count cell. Blank = 0. '9.551' is nine thousand five hundred fifty-one (dotted thousands,
    2023-T1 riders file). Anything else (decimals, commas, text) is a trap and stops the run: a plain
    float() would read '9.551' as 9.551 and silently drop ~670k riders from 2023."""
    if x is None:
        return 0
    if isinstance(x, (int,)) and not isinstance(x, bool):
        return x
    if isinstance(x, float):
        check(x.is_integer(), f"non-integer count {x!r}")
        return int(x)
    s = str(x).strip()
    if s == "":
        return 0
    if _INT.match(s):
        return int(s)
    if _DOTTED.match(s):
        return int(s.replace(".", ""))
    raise TrapError(f"count cell {x!r} is not an integer or a dotted-thousands integer")


def es_decimal(x: str) -> float:
    """Spanish decimal: '1.234.567,89' or '305687108,8' -> float."""
    s = str(x).strip()
    check(re.match(r"^-?[\d\.]*\d(,\d+)?$", s) is not None, f"not a Spanish decimal: {x!r}")
    return float(s.replace(".", "").replace(",", "."))


# ---------------------------------------------------------------- numbers registry

class Numbers:
    def __init__(self) -> None:
        self.items: dict[str, dict] = {}

    def add(self, id: str, value, unit: str, label_es: str, definition: str, datasets: list[str],
            script: str, caveat: str = "") -> None:
        check(id not in self.items, f"duplicate number id {id}")
        if isinstance(value, float):
            check(value == value, f"NaN for {id}")
        self.items[id] = {"id": id, "value": value, "unit": unit, "label_es": label_es,
                          "definition": definition, "datasets": datasets,
                          "script": f"pipeline/bus/{script}", "caveat": caveat}

    def __getitem__(self, k):
        return self.items[k]["value"]

    def dump(self, path: Path) -> None:
        path.write_text(json.dumps(list(self.items.values()), ensure_ascii=False, indent=1) + "\n",
                        encoding="utf-8")


def pct(new: float, old: float) -> float:
    return round(100.0 * (new / old - 1.0), 2)


# Dataset tags used in numbers.json "datasets"; README lists what each one is.
DS_RIDERS = "ODB:bizkaibus#personas-viajeras-por-tipo-de-titulo"
DS_TRIPS = "ODB:bizkaibus-expediciones-refuerzos#programadas+refuerzos"
DS_GEO = "ODB:informacion-geografica-de-rutas-y-paradas-de-bizkaibus"
DS_IRPF = "ODB:memoria-anual-hacienda-foral-irpf#AV111-2023"
DS_MEM24 = "DFB:memoria-bizkaibus-2024"
DS_MEM25 = "DFB:memoria-bizkaibus-2025"
DS_FARES = "DFB:acuerdos-descuentos-barik-bizkaibus"
