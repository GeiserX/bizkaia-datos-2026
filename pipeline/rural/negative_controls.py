"""Prove the trap checks can fail: feed each one a deliberately broken input and require a TrapError.
run.py calls this first; if any check stays green on broken input, the whole pipeline stops."""
from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from common import TrapError, decimal_comma, dotted_int, read_semicolon_csv, strict_int


def must_fail(name: str, fn) -> str:
    try:
        fn()
    except TrapError as e:
        return f"OK  {name}: failed as it should ({str(e).splitlines()[0][:110]})"
    raise SystemExit(f"NEGATIVE CONTROL BROKEN: '{name}' accepted a broken input")


def run(paths: dict) -> list[str]:
    import births
    import external
    import registry

    out = []
    tmp = Path(tempfile.mkdtemp(prefix="rural-negctl-"))
    try:
        # 1. Dotted thousands in a registry census value ('1.234' would be read as 1.234 by float()).
        out.append(must_fail("dotted thousands in CENSO", lambda: strict_int("1.234", "test")))
        # 2. A plain float()-style read of a GV value: '41.809' must not pass as a decimal-comma number.
        out.append(must_fail("dotted number in a decimal-comma field", lambda: decimal_comma("41.809", "test")))
        out.append(must_fail("decimal in a dotted-thousands field", lambda: dotted_int("41,8", "test")))
        # 3. Header change: rename one column of a real registry file.
        src = paths["registry"][2025]
        bad = tmp / "registro_bad_header.csv"
        b = src.read_bytes().decode("utf-8-sig").replace("ERROLDA/CENSO", "ERROLDA/CENSO_TOTAL", 1)
        bad.write_text(b, encoding="utf-8-sig")
        out.append(must_fail("registry header change", lambda: read_semicolon_csv(bad, registry.HEADER, "test")))
        # 4. Duplicate extraction: give the 2024 births slot the 2023 file (same name trap, _20250529).
        dup = {2023: paths["births"][2023], 2024: paths["births"][2023]}
        out.append(must_fail("duplicate births extraction", lambda: births.load(dup)))
        # 5. Wrong ejercicio: feed the ejercicio-2025 registry file as 2024.
        out.append(must_fail("registry ejercicio mismatch", lambda: registry.load({2024: paths["registry"][2025]})))
        # 6. File changed after download: sha256 no longer matches MANIFEST.tsv.
        tampered = paths["gv_milk"][2025]
        keep = tampered.read_bytes()
        try:
            tampered.write_bytes(keep.replace(b"41.809", b"41.808", 1))
            out.append(must_fail("raw file tampered after download", lambda: external.check_manifest(tampered)))
        finally:
            tampered.write_bytes(keep)
        # 7. GV milk row that does not add up (venta central edited).
        bad_gv = tmp / "gv_bad.csv"
        bad_gv.write_bytes(keep.replace(b"41.809", b"40.809", 1))
        out.append(must_fail("GV milk components do not add up", lambda: external.parse_gv_milk(bad_gv, 2025)))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return out
