"""
Endpoint spetsifikatsiyasi (CODE-040) — `spec/endpoints_spec.json` (api.greenwhite.uz hujjati, Postman kolleksiya)
ustidan: endpoint nomi → path, body namunasi, javob kalitlari.
"""
import json
import re
from dataclasses import dataclass
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

SPEC_FILE = Path(__file__).parent / "spec" / "endpoints_spec.json"
LIMITS_KEY = "limits"       # hujjat «Overview»: Documents javoblarida kompaniya limiti bloki
_BASE_PREFIX = "/xtrade"    # D-API-12: bitta endpoint path'i hujjatda base prefiksi bilan yozilgan


# Hujjatda javob namunasi yo'q endpointlar: asosiy kalit haqiqiy so'rov bilan tasdiqlangan (CODE-040_tekshiruv.json).
VERIFIED_MAIN_KEYS = {"Return to suppliers / Export": "return"}      # D-API-13


@dataclass(frozen=True)
class Endpoint:
    name: str
    folder: str
    path: str
    body_raw: str               # hujjatdagi so'rov body namunasi (matn)
    pre_blocks: tuple           # hujjatdagi kod bloklari (so'rov, javob namunalari)
    resp_params: tuple          # hujjat jadvalidagi javob parametr nomlari (yassi ro'yxat)

    @property
    def is_export(self) -> bool:
        return "export" in self.path.rsplit("$", 1)[-1]

    @property
    def _json_blocks(self) -> tuple:
        """Hujjatdagi `{`/`[` bilan boshlanuvchi kod bloklari: [0] — so'rov, [1] — javob namunasi."""
        return tuple(b for b in self.pre_blocks if b.strip()[:1] in ("{", "["))

    @property
    def request_sample(self) -> dict | None:
        """So'rov body namunasi: hujjat sahifasidagi blok; yo'q/yaroqsiz bo'lsa — Postman body."""
        blocks = self._json_blocks
        parsed = _loads_lenient(blocks[0]) if blocks else None
        return parsed if isinstance(parsed, dict) else _loads_lenient(self.body_raw)

    @property
    def response_sample(self) -> dict | None:
        """Hujjatdagi javob namunasi (so'rov blokidan keyingi JSON blok). Hujjatda yo'q/yaroqsiz bo'lsa — None."""
        blocks = self._json_blocks
        parsed = _loads_lenient(blocks[1]) if len(blocks) > 1 else None
        return parsed if isinstance(parsed, dict) else None

    @property
    def main_key(self) -> str | None:
        """Javobdagi asosiy massiv kaliti (`order`, `inventory`, `data` …) — hujjat namunasidan."""
        sample = self.response_sample or {}
        return next((k for k, v in sample.items() if isinstance(v, list)), None) or VERIFIED_MAIN_KEYS.get(self.name)


def _loads_lenient(text: str):
    """Hujjat namunasi JSON'i: izoh (//…), tushib qolgan/ortiqcha vergullarni tuzatib o'qiydi. Bo'lmasa None."""
    if not text or not text.strip():
        return None
    try:
        return json.loads(text)
    except ValueError:
        fixed = re.sub(r"//[^\n\"]*(?=\n|$)", "", text)                   # qator oxiridagi izoh
        fixed = re.sub(r'("|\d|\]|\}|null)(\s*\n\s*")', r"\1,\2", fixed)   # qatorlar orasida vergul yo'q
        fixed = re.sub(r",(\s*[\]}])", r"\1", fixed)                       # yopuvchi qavs oldidagi vergul
        try:
            return json.loads(fixed)
        except ValueError:
            return None


@lru_cache(maxsize=1)
def endpoints() -> tuple:
    items = json.loads(SPEC_FILE.read_text(encoding="utf-8"))
    result = []
    for e in items:
        path = e["path"]
        if path.startswith(_BASE_PREFIX + "/"):
            path = path[len(_BASE_PREFIX):]
        result.append(Endpoint(
            name=e["name"], folder=e["folder"], path=path, body_raw=e.get("body") or "",
            pre_blocks=tuple(e.get("pre_blocks") or ()),
            resp_params=tuple(p["param"].strip() for p in e.get("resp_params") or ()),
        ))
    return tuple(result)


def endpoint(name: str) -> Endpoint:
    for e in endpoints():
        if e.name == name:
            return e
    raise KeyError(f"spec'da endpoint yo'q: {name}")


def export_endpoints() -> tuple:
    """30 ta: 28 ta `$export` + Inventory Balance + Equipment Balance (`$export_data`)."""
    return tuple(e for e in endpoints() if e.is_export)


def key_paths(sample, prefix: str = "") -> set:
    """Kalit yo'llari: {'order[]', 'order[].deal_id', 'order[].order_products[].price', …}.
    Massivda barcha obyekt-elementlar kalitlari birlashtiriladi (ixtiyoriy maydon 1-yozuvda bo'lmasligi mumkin)."""
    paths = set()
    if isinstance(sample, dict):
        for k, v in sample.items():
            here = f"{prefix}.{k}" if prefix else k
            if isinstance(v, list):
                here += "[]"
            paths.add(here)
            paths |= key_paths(v, here)
    elif isinstance(sample, list):
        for item in sample:
            if isinstance(item, dict):
                paths |= key_paths(item, prefix)
    return paths


def empty_arrays(sample, prefix: str = "") -> set:
    """Hech bir yozuvda elementi bo'lmagan massivlar yo'llari — ularning ichki kalitlarini solishtirib bo'lmaydi."""
    seen: dict = {}

    def walk(node, pfx):
        if isinstance(node, dict):
            for k, v in node.items():
                here = f"{pfx}.{k}" if pfx else k
                if isinstance(v, list):
                    here += "[]"
                    seen[here] = seen.get(here, False) or any(isinstance(x, dict) for x in v)
                walk(v, here)
        elif isinstance(node, list):
            for item in node:
                walk(item, pfx)

    walk(sample, prefix)
    return {path for path, filled in seen.items() if not filled}


def contract_diff(expected_sample: dict, actual: dict) -> dict:
    """Hujjat namunasi ↔ haqiqiy javob: {'yetishmayotgan': [hujjatda bor, javobda yo'q], 'ortiqcha': [aksincha],
    'solishtirilmagan': [javobda bo'sh massivlar — ichki kalitlari tekshirilmadi]}."""
    actual = {k: v for k, v in actual.items() if k != LIMITS_KEY}    # limits — umumiy blok, alohida qayd etiladi
    expected, got = key_paths(expected_sample), key_paths(actual)
    blind = empty_arrays(actual)
    hidden = lambda p: any(p.startswith(b + ".") for b in blind)     # noqa: E731
    return {
        "yetishmayotgan": sorted(p for p in expected - got if not hidden(p)),
        "ortiqcha": sorted(got - expected),
        "solishtirilmagan": sorted(b for b in blind if any(p.startswith(b + ".") for p in expected)),
    }


def export_filter(ep: Endpoint, filial_code: str, today: date | None = None) -> dict:
    """`$export` uchun TOR filtr — faqat hujjat namunasida bor kalitlar to'ldiriladi, qolganlari yuborilmaydi:
    filial_code(s) = filial; begin/end_modified_on = kecha…bugun; Balance: begin/end_date = bugun;
    limit/offset = 5/0; column_list namunadagidek; price_type_codes = []."""
    today = today or date.today()
    fmt = "%d.%m.%Y"
    sample = ep.request_sample or {}
    body = {}
    for key, value in sample.items():
        if key == "filial_code":
            body[key] = filial_code
        elif key == "filial_codes":
            item = {"filial_code": filial_code}
            body[key] = [item] if isinstance(value, list) else item
        elif key == "begin_modified_on":
            body[key] = (today - timedelta(days=1)).strftime(fmt)
        elif key in ("end_modified_on", "begin_date", "end_date"):
            body[key] = today.strftime(fmt)
        elif key == "limit":
            body[key] = "5"
        elif key == "offset":
            body[key] = "0"
        elif key == "column_list":
            body[key] = value
        elif key == "price_type_codes":
            body[key] = []
    return body
