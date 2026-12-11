"""
Known-bug (ma'lum bug) mexanizmi — T18 «Кадры и зарплата».

Ishlatish:
    from tests.xtrade.kadry_zarplata.known_bug import known_bug

    @known_bug("QAERR-T18-004")
    def test_qaerr_t18_004_...(kz_page, ...):
        ...  # assert KUTILGAN (test case) natijaga yoziladi — bugli natijaga moslanmaydi

`known_bugs.json` dagi yozuv:
    {"QAERR-T18-004": {"bug": "BUG-191", "jira": "", "holat": "open", "sabab": "..."}}

Qoidalar (conftest.py → pytest_collection_modifyitems):
  - holat = "open"  → xfail(strict=True, raises=AssertionError, reason="QAERR-… BUG-… : sabab").
                      Faqat AssertionError XFAIL bo'ladi; Playwright Timeout va boshqa xatolar FAILED.
                      Test assert'da yiqilsa XFAIL (kutilgan),
                      o'tib ketsa XPASS(strict) = FAILED → bug tuzatilgan, json da holat'ni "fixed" qiling.
  - holat = "fixed" → xfail qo'yilmaydi, test oddiy test kabi o'tishi SHART.
  - ID json da yo'q yoki holat noma'lum → kolleksiya xatosi (jim o'tib ketmaydi).
  - Allure: har known-bug testga `known_bug=<QAERR-ID>` label va `bug=<BUG-…>` label qo'yiladi.
"""
import json
from pathlib import Path

import pytest

KNOWN_BUGS_PATH = Path(__file__).with_name("known_bugs.json")
HOLATLAR = {"open", "fixed"}


def known_bug(qaerr_id: str):
    """Testni known_bugs.json dagi QAERR-ID ga bog'laydi (marker: known_bug)."""
    return pytest.mark.known_bug(qaerr_id)


def load_known_bugs(path: Path = KNOWN_BUGS_PATH) -> dict:
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    for qid, rec in data.items():
        holat = rec.get("holat")
        if holat not in HOLATLAR:
            raise ValueError(f"{path.name}: {qid} holat={holat!r}; mumkin: {sorted(HOLATLAR)}")
    return data
