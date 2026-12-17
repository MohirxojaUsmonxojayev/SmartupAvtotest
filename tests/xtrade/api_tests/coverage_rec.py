"""API qamrovi yozuvchisi (CODE-046): qaysi test qaysi endpoint'ni chaqirdi, nechta maydon solishtirdi, UI darajasi.
Sessiya oxirida `test-results/api_calls.json` ga yoziladi; `scripts/api_coverage.py` uni junit.xml bilan birlashtiradi.
Joriy test conftest'dagi autouse fixture orqali o'rnatiladi (module-scope fixture chaqiruvlari — birinchi testga yoziladi)."""
import json
from pathlib import Path

CALLS_FILE = Path("test-results") / "api_calls.json"
_UI_RANK = {"ro'yxat": 1, "forma": 2}
_calls: dict[str, dict] = {}
_current: str | None = None


def start(nodeid: str) -> None:
    global _current
    _current = nodeid


def _rec() -> dict | None:
    if _current is None:
        return None
    return _calls.setdefault(_current, {"paths": [], "fields": 0, "ui": None})


def path(p: str) -> None:
    rec = _rec()
    if rec is not None and p not in rec["paths"]:
        rec["paths"].append(p)


def fields(n: int) -> None:
    rec = _rec()
    if rec is not None:
        rec["fields"] += n


def ui(level: str) -> None:
    rec = _rec()
    if rec is not None and _UI_RANK[level] > _UI_RANK.get(rec["ui"], 0):
        rec["ui"] = level


def dump() -> None:
    if not _calls:
        return
    CALLS_FILE.parent.mkdir(parents=True, exist_ok=True)
    CALLS_FILE.write_text(json.dumps(_calls, ensure_ascii=False, indent=1), encoding="utf-8")
