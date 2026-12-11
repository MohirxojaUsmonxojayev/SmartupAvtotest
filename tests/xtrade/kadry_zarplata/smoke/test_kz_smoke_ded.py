"""
Smoke — Виды удержаний (TC-KDR-DED-002…006; COWORK-005: 002/005/006 eskirgan, 003 KDR-003, 004 KDR-004).
DED-006: nom `QA-DED-<run>` (TC literal «QA-DED-1» har run'da to'qnashardi); o'chirish so'rovi «Удалить вид удержаний …?».
"""
from qase.pytest import qase

from utils.step import title

from ..known_bug import known_bug
from ..pages.oper_type_page import OperTypePage
from . import _oper
from ._common import tc

FORM = ["Название *", "Альтернативное название", "Код", "Порядковый номер", "Примечание", "По настройкам должности",
        "По виду удержания"]
VIEW = ["Название", "Код", "Порядковый номер", "Альтернативное название", "Бухгалтерский учет", "Вид операции",
        "Примечание", "Счет дебет", "Физическое лицо", "Счет кредит", "Создал", "Дата создания"]


def _ot(kz_page, kz_server) -> OperTypePage:
    return OperTypePage(kz_page, kz_server["base_url"], "deduction")


@qase.id(64)  # TC-KDR-DED-002
@title("TC-KDR-DED-002: Qator bosilganda amal tugmalari chiqadi")
def test_kz_smoke_ded_002(kz_page, kz_server):
    tc("TC-KDR-DED-002")
    acts = _oper.row_actions(_ot(kz_page, kz_server))
    assert acts == _oper.ACTIONS, f"Amallar: {acts}"


@known_bug("QAERR-T18-020")
@qase.id(65)  # TC-KDR-DED-003
@title("TC-KDR-DED-003: Ko'rish sahifasi: maydonlar (to'g'ri imlo) va tablar")
def test_kz_smoke_ded_003(kz_page, kz_server):
    tc("TC-KDR-DED-003")
    r = _oper.view_labels(_ot(kz_page, kz_server), VIEW)
    print(f"[DED-003] {r}")
    assert r["tabs"] and not any(r["tabs"].values()), f"Tablar: {r['tabs']}"
    assert not r["always_missing"], f"Ko'rishda yo'q yorliqlar: {r['always_missing']}"
    assert not r["typos"], f"Imlo xatosi (KDR-003): {r['typos']}"


@known_bug("QAERR-T18-021")
@qase.id(66)  # TC-KDR-DED-004
@title("TC-KDR-DED-004: Yaratish formasi: maydonlar, i18n oper_type.json 200")
def test_kz_smoke_ded_004(kz_page, kz_server, kz_i18n):
    tc("TC-KDR-DED-004")
    miss, st = _oper.create_form(_ot(kz_page, kz_server), FORM, kz_i18n, "mpr/oper_type.json")
    assert not miss, f"Formada yo'q: {miss}"
    assert st == [200], f"oper_type.json status: {st}"


@qase.id(67)  # TC-KDR-DED-005
@title("TC-KDR-DED-005: Validatsiya: majburiy maydonlarsiz saqlash rad etiladi")
def test_kz_smoke_ded_005(kz_page, kz_server):
    tc("TC-KDR-DED-005")
    red, dialogs, still = _oper.empty_save(_ot(kz_page, kz_server))
    assert dialogs == 0, f"Tasdiq/xato oynasi chiqdi ({dialogs})"
    assert "Название *" in red, f"Qizil maydonlar: {red}"
    assert still, "Forma yopildi"


@qase.id(68)  # TC-KDR-DED-006
@title("TC-KDR-DED-006: CRUD: yaratish → ko'rish → tahrir → o'chirish")
def test_kz_smoke_ded_006(kz_page, kz_server, kz_data):
    tc("TC-KDR-DED-006")
    d = kz_data["d"]
    name, code = f"QA-DED-{d}", f"QADED{d}"
    r = _oper.crud(_ot(kz_page, kz_server), name, code, None, "Удержание (просмотр)", "Вид удержание (изменение)")
    print(f"[DED-006] {r}")
    assert r["view"] == (name, code), f"Ko'rish: {r['view']}"
    assert r["edit_err"] is None and r["edited_in_list"], f"Tahrir: xato={r['edit_err']}, ro'yxatda={r['edited_in_list']}"
    want = f"Удалить вид удержаний {r['edited']}?"
    assert want in r["delete_text"], f"O'chirish so'rovi: {r['delete_text']!r}, kutilgan «{want}»"
