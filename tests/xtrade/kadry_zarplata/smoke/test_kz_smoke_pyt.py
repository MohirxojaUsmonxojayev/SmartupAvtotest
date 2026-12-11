"""
Smoke — Виды выплат (TC-KDR-PYT-002…007; COWORK-005: 007 mos, 002/005 eskirgan, 003 KDR-003, 004 KDR-004, 006 KDR-001).
"""
from qase.pytest import qase

from utils.step import step, title

from ..known_bug import known_bug
from ..pages.oper_type_page import OperTypePage
from . import _oper
from ._common import tc

FORM = ["Название *", "Альтернативное название", "Код", "Порядковый номер", "Примечание", "Счёт дебет *"]
VIEW = ["Название", "Код", "Порядковый номер", "Альтернативное название", "Бухгалтерский учет", "Вид операции",
        "Примечание", "Счет дебет", "Сотрудник", "Создал", "Дата создания"]
DEBIT = "0000. Остатки"


def _ot(kz_page, kz_server) -> OperTypePage:
    return OperTypePage(kz_page, kz_server["base_url"], "payout")


@qase.id(70)  # TC-KDR-PYT-002
@title("TC-KDR-PYT-002: Qator bosilganda amal tugmalari chiqadi")
def test_kz_smoke_pyt_002(kz_page, kz_server):
    tc("TC-KDR-PYT-002")
    acts = _oper.row_actions(_ot(kz_page, kz_server))
    assert acts == _oper.ACTIONS, f"Amallar: {acts}"


@known_bug("QAERR-T18-020")
@qase.id(71)  # TC-KDR-PYT-003
@title("TC-KDR-PYT-003: Ko'rish sahifasi: maydonlar (to'g'ri imlo) va tablar")
def test_kz_smoke_pyt_003(kz_page, kz_server):
    tc("TC-KDR-PYT-003")
    r = _oper.view_labels(_ot(kz_page, kz_server), VIEW)
    print(f"[PYT-003] {r}")
    assert r["tabs"] and not any(r["tabs"].values()), f"Tablar: {r['tabs']}"
    assert not r["always_missing"], f"Ko'rishda yo'q yorliqlar: {r['always_missing']}"
    assert not r["typos"], f"Imlo xatosi (KDR-003): {r['typos']}"


@known_bug("QAERR-T18-021")
@qase.id(72)  # TC-KDR-PYT-004
@title("TC-KDR-PYT-004: Yaratish formasi: maydonlar, i18n oper_type.json 200")
def test_kz_smoke_pyt_004(kz_page, kz_server, kz_i18n):
    tc("TC-KDR-PYT-004")
    miss, st = _oper.create_form(_ot(kz_page, kz_server), FORM, kz_i18n, "mpr/oper_type.json")
    assert not miss, f"Formada yo'q: {miss}"
    assert st == [200], f"oper_type.json status: {st}"


@qase.id(73)  # TC-KDR-PYT-005
@title("TC-KDR-PYT-005: Validatsiya: majburiy maydonlarsiz saqlash rad etiladi")
def test_kz_smoke_pyt_005(kz_page, kz_server):
    tc("TC-KDR-PYT-005")
    red, dialogs, still = _oper.empty_save(_ot(kz_page, kz_server))
    assert dialogs == 0, f"Tasdiq/xato oynasi chiqdi ({dialogs})"
    assert {"Название *", "Счёт дебет *"} <= set(red), f"Qizil maydonlar: {red}"
    assert still, "Forma yopildi"


@known_bug("QAERR-T18-019")
@qase.id(74)  # TC-KDR-PYT-006
@title("TC-KDR-PYT-006: CRUD: yaratish → ko'rish → tahrir → o'chirish")
def test_kz_smoke_pyt_006(kz_page, kz_server, kz_data):
    tc("TC-KDR-PYT-006")
    d = kz_data["d"]
    name, code = f"QA-PAY-{d}", f"QAPAY{d}"
    r = _oper.crud(_ot(kz_page, kz_server), name, code, DEBIT, "Виды выплат (просмотр)", "Виды выплат (изменение)")
    print(f"[PYT-006] {r}")
    assert r["view"] == (name, code), f"Ko'rish: {r['view']}"
    assert r["edit_err"] is None and r["edited_in_list"], f"Tahrir: xato={r['edit_err']}, ro'yxatda={r['edited_in_list']}"
    want = f"Удалить вид выплаты {r['edited']}?"
    assert want in r["delete_text"], f"O'chirish so'rovi: {r['delete_text']!r}, kutilgan «{want}»"


@qase.id(75)  # TC-KDR-PYT-007
@title("TC-KDR-PYT-007: Salbiy: «Счёт дебет» tanlanmasa saqlanmaydi")
def test_kz_smoke_pyt_007(kz_page, kz_server, kz_data):
    tc("TC-KDR-PYT-007")
    red, dialogs, still = _oper.empty_save(_ot(kz_page, kz_server), name=f"QA-PAY-2-{kz_data['d']}")
    assert dialogs == 0, f"Oyna chiqdi ({dialogs})"
    assert "Счёт дебет *" in red, f"Qizil maydonlar: {red}"
    assert still, "Forma yopildi (yozuv yaratilgan bo'lishi mumkin)"
