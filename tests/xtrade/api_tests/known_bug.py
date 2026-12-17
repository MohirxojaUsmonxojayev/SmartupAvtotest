"""Known-bug mexanizmi — API testlar (CODE-041). T18 dagi bilan bir xil qoida, o'z fayli: `known_bugs.json`.

    @known_bug("API-BUG-001")            yoki   pytest.param(..., marks=known_bug("API-BUG-002"))

holat "open"  → xfail(strict=True, raises=AssertionError): assert KUTILGAN natijaga yoziladi, bug bor paytda XFAIL;
                o'tib ketsa XPASS(strict) = FAILED → bug tuzatilgan, json da holat "fixed" qilinadi.
holat "fixed" → oddiy test. ID json da yo'q / holat noma'lum → kolleksiya xatosi.
"""
import json
from pathlib import Path

import pytest

KNOWN_BUGS_PATH = Path(__file__).with_name("known_bugs.json")
HOLATLAR = {"open", "fixed"}


def known_bug(bug_id: str):
    return pytest.mark.known_bug(bug_id)


def load_known_bugs(path: Path = KNOWN_BUGS_PATH) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    for bug_id, rec in data.items():
        if rec.get("holat") not in HOLATLAR:
            raise ValueError(f"{path.name}: {bug_id} holat={rec.get('holat')!r}; mumkin: {sorted(HOLATLAR)}")
    return data
