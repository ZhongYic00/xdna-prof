"""Host-only artifact diff (the old ``txn_dump``/``design_diff`` counterpart).

Compares two build/RTC directories by **content hash** over text artifacts.
ELF files are excluded by default: aiecc embeds a random XRT UUID, so
byte-identical ELF comparison is not a valid criterion (see the project documentation).
"""

from __future__ import annotations

import difflib
import hashlib
from pathlib import Path

TEXT_SUFFIXES = {".mlir", ".cc", ".c", ".h", ".hpp", ".s", ".json", ".txt", ".py", ".csv"}


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def collect(root: str | Path, *, include_elf: bool = False) -> dict[str, str]:
    root = Path(root).resolve()
    out: dict[str, str] = {}
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        if p.suffix == ".elf" and not include_elf:
            continue
        if p.suffix not in TEXT_SUFFIXES and p.name not in ("design.mlir", "input_with_addresses.mlir"):
            continue
        rel = str(p.relative_to(root))
        out[rel] = _sha256(p)
    return out


def diff(a: str | Path, b: str | Path, *, include_elf: bool = False, text_diff: bool = False) -> dict:
    ra, rb = Path(a).resolve(), Path(b).resolve()
    ha, hb = collect(ra, include_elf=include_elf), collect(rb, include_elf=include_elf)
    only_a = sorted(set(ha) - set(hb))
    only_b = sorted(set(hb) - set(ha))
    changed = sorted(k for k in set(ha) & set(hb) if ha[k] != hb[k])
    equal = not (only_a or only_b or changed)

    diffs = {}
    if text_diff:
        for rel in changed[:50]:
            try:
                la = (ra / rel).read_text(encoding="utf-8", errors="replace").splitlines()
                lb = (rb / rel).read_text(encoding="utf-8", errors="replace").splitlines()
            except Exception:
                continue
            diffs[rel] = "".join(difflib.unified_diff(la, lb, fromfile=f"a/{rel}", tofile=f"b/{rel}",
                                                      n=2))[:20000]

    return {
        "schema": "xdna.txn/v1",
        "a": str(ra),
        "b": str(rb),
        "equal": equal,
        "only_a": only_a,
        "only_b": only_b,
        "changed": changed,
        "diffs": diffs,
        "counts": {"a": len(ha), "b": len(hb), "changed": len(changed)},
    }
