"""
Smoke — Виды начислений (TC-KDR-ACC-002…008; COWORK-005: 002/007/008 mos, 005 eskirgan, 003 KDR-003, 004 KDR-004,
006 KDR-001). ACC-003: birinchi qator; bug assert — imlo («Вид операции», «Счет дебет», KDR-003); faqat qiymat bo'lsa
chiqadigan yorliqlar (_oper.CONDITIONAL) Allure'ga yoziladi.
ACC-009 (CODE-014): o'z QA-KZ вид начисления (10/1/12) → Расчет 1 000 000 (TC) → Проводки; tur va hisob qoladi.
ACC-006: tahrir nomi `<nom>e` (TC literal «QA-ACC-1e» mavjud yozuv bilan to'qnashadi → BUG-202, u bugs/017 da).
"""
import datetime

import allure
from qase.pytest import qase

from utils.step import step, title

from ..data import ACC9, names
from ..known_bug import known_bug
from ..pages.book_page import BookPage
from ..pages.oper_type_page import OperTypePage
from . import _oper
from ._common import tc

FORM = ["Название *", "Альтернативное название", "Код", "Порядковый номер", "Примечание", "Облагается НДФЛ",
        "Облагается ИНПС", "Облагается ЕСП", "По настройкам должности", "По виду начисления"]
VIEW = ["Название", "Код", "Порядковый номер", "Альтернативное название", "Бухгалтерский учет", "Вид операции",
        "Ставка НДФЛ (%)", "ИНПС (%)", "ЕСП (%)", "Примечание", "Счет дебет", "Счет кредит", "Создал", "Дата создания"]


def _ot(kz_page, kz_server) -> OperTypePage:
    return OperTypePage(kz_page, kz_server["base_url"], "accrual")


@qase.id(55)  # TC-KDR-ACC-002
@title("TC-KDR-ACC-002: Qator bosilganda amal tugmalari chiqadi")
def test_kz_smoke_acc_002(kz_page, kz_server):
    tc("TC-KDR-ACC-002")
    acts = _oper.row_actions(_ot(kz_page, kz_server))
    assert acts == _oper.ACTIONS, f"Amallar: {acts}"


@known_bug("QAERR-T18-020")
@qase.id(56)  # TC-KDR-ACC-003
@title("TC-KDR-ACC-003: Ko'rish sahifasi: maydonlar (to'g'ri imlo) va tablar")
def test_kz_smoke_acc_003(kz_page, kz_server):
    tc("TC-KDR-ACC-003")
    r = _oper.view_labels(_ot(kz_page, kz_server), VIEW)
    print(f"[ACC-003] {r}")
    assert r["tabs"] and not any(r["tabs"].values()), f"Tablar: {r['tabs']}"
    assert not r["always_missing"], f"Ko'rishda yo'q yorliqlar: {r['always_missing']}"
    assert not r["typos"], f"Imlo xatosi (KDR-003): {r['typos']}"


@known_bug("QAERR-T18-021")
@qase.id(57)  # TC-KDR-ACC-004
@title("TC-KDR-ACC-004: Yaratish formasi: maydonlar, i18n oper_type.json 200")
def test_kz_smoke_acc_004(kz_page, kz_server, kz_i18n):
    tc("TC-KDR-ACC-004")
    miss, st = _oper.create_form(_ot(kz_page, kz_server), FORM, kz_i18n, "mpr/oper_type.json")
    assert not miss, f"Formada yo'q: {miss}"
    assert st == [200], f"oper_type.json status: {st}"


@qase.id(58)  # TC-KDR-ACC-005
@title("TC-KDR-ACC-005: Validatsiya: majburiy maydonlarsiz saqlash rad etiladi")
def test_kz_smoke_acc_005(kz_page, kz_server):
    tc("TC-KDR-ACC-005")
    red, dialogs, still = _oper.empty_save(_ot(kz_page, kz_server))
    assert dialogs == 0, f"Tasdiq/xato oynasi chiqdi ({dialogs})"
    assert "Название *" in red, f"Qizil maydonlar: {red}"
    assert still, "Forma yopildi (yozuv yaratilgan bo'lishi mumkin)"


@known_bug("QAERR-T18-019")
@qase.id(59)  # TC-KDR-ACC-006
@title("TC-KDR-ACC-006: CRUD: yaratish → ko'rish → tahrir → o'chirish")
def test_kz_smoke_acc_006(kz_page, kz_server, kz_data):
    tc("TC-KDR-ACC-006")
    d = kz_data["d"]
    name, code = f"QA-ACC-{d}", f"QAACC{d}"
    r = _oper.crud(_ot(kz_page, kz_server), name, code, None, "Начисление (просмотр)", "Виды начисления (изменение)")
    print(f"[ACC-006] {r}")
    assert r["view"] == (name, code), f"Ko'rish: {r['view']}"
    assert r["edit_err"] is None and r["edited_in_list"], f"Tahrir: xato={r['edit_err']}, ro'yxatda={r['edited_in_list']}"
    want = f"Удалить вид начисления {r['edited']}?"
    assert want in r["delete_text"], f"O'chirish so'rovi: {r['delete_text']!r}, kutilgan «{want}»"


@qase.id(60)  # TC-KDR-ACC-007
@title("TC-KDR-ACC-007: «По виду начисления» tanlanganda Счёт дебет / Счёт кредит (majburiy) chiqadi")
def test_kz_smoke_acc_007(kz_page, kz_server):
    tc("TC-KDR-ACC-007")
    ot = _ot(kz_page, kz_server)
    ot.open_create()
    before = ot.form_labels()
    with step("1 - «По виду начисления»", expected="Счёт дебет *, Счёт кредит *"):
        kz_page.get_by_text("По виду начисления", exact=True).first.click()
        kz_page.wait_for_timeout(1_200)
        after = ot.form_labels()
    with step("2 - «Закрыть»", expected="xato oynasi yo'q"):
        ot.b.click_button("Закрыть")
        kz_page.wait_for_timeout(1_200)
        err = ot.error_dialog_text()
    assert "Счёт дебет *" not in before, f"Счёт дебет tanlovdan oldin ham bor: {before}"
    assert {"Счёт дебет *", "Счёт кредит *"} <= set(after), f"Yorliqlar: {after}"
    assert err is None, f"Xato: {err}"


@qase.id(61)  # TC-KDR-ACC-008
@title("TC-KDR-ACC-008: Salbiy: takroriy «Код» (00101) bilan yaratish")
def test_kz_smoke_acc_008(kz_page, kz_server, kz_data):
    tc("TC-KDR-ACC-008")
    ot = _ot(kz_page, kz_server)
    name = f"QA-ACC-2-{kz_data['d']}"
    with step(f"1 - Название {name}, Код 00101 → Сохранить", expected="takroriy kod xabari; yozuv yaratilmaydi"):
        err = ot.create(name, "00101")
        print(f"[ACC-008] {err!r}")
        if err is None:              # kutilmagan: yaratilgan — o'z yozuvini tozalash, keyin yiqilish
            ot.delete(name)
    assert err is not None and "Код уже существует" in err, f"Xabar: {err!r}"


# ======================================================================================================================
# CODE-014: TC-KDR-ACC-009 (kashfiyot 13.11, COWORK-009)
# ======================================================================================================================
@qase.id(62)  # TC-KDR-ACC-009
@title("TC-KDR-ACC-009: O'z stavkali вид начисления (НДФЛ 10 %, ИНПС 1 %, ЕСП 12 %): hisob va Проводки")
def test_kz_smoke_acc_009(kz_page, kz_server, kz_data, kz_employee):
    tc("TC-KDR-ACC-009")
    base = kz_server["base_url"]
    ot, book = _ot(kz_page, kz_server), BookPage(kz_page, base)
    n = names(kz_data["d"], "ACC9")
    vid, hname, code = n["oper_type"], n["hisob"], f"QAACC9{kz_data['d']}"
    r, amt = ACC9, ACC9["amount"]
    want_line = {"employee": kz_employee, "accrued": amt, "to_pay": amt * (100 - r["ndfl"]) // 100,
                 "ndfl": amt * r["ndfl"] // 100, "inps": amt * r["inps"] // 100, "esp": amt * r["esp"] // 100}

    with step(f"2-3 - «Создать»: {vid}, Код {code}; НДФЛ {r['ndfl']}, ИНПС {r['inps']}, ЕСП {r['esp']}; "
              "«По настройкам должности» → «Сохранить»", expected="ro'yxatda Наличие НДФЛ/ИНПС/ЕСП = Да, Процент 10 / 1 / 12"):
        ot_id = ot.create_accrual_rates(vid, code, r["ndfl"], r["inps"], r["esp"])
        lrow = ot.list_row(vid, ready="Статус")
        allure.attach(str(lrow), name="ro'yxat qatori", attachment_type=allure.attachment_type.TEXT)
    with step(f"4 - Расчет: {vid}, Месяц joriy, {hname}, «+» → {kz_employee}, {amt:,} (Tab)",
              expected=f"{want_line}; shapka Начислено {amt:,}, Удержано {want_line['ndfl']:,}"):
        book.open_add(ot_id)
        book.fill_header(datetime.date.today().month, hname)
        book.add_line(kz_employee, amt)
        lines = book.lines(full=True)
        head = {k: book.header_value(k) for k in ("Начислено", "Удержано")}
        book.save()
    with step("5 - «Провести» → «Да»", expected="Проведено «Да»"):
        book.list_post_action(hname, "Провести")
        posted = book.list_row(hname)["Проведено"]
        acts = book.list_actions(hname)
    with step("6 - «Проводки»", expected="4 ta: Начислено, НДФЛ, ИНПС, ЕСП (hisob raqamlari — faqat ma'lumot)"):
        prov = book.transactions() if "Проводки" in acts else {"journals": [], "rows": [], "text": ""}
        allure.attach("\n".join(f"Дт {x['debit']} {x['debit_sub']} / Кт {x['credit']} {x['credit_sub']}: {x['amount']:,.0f}"
                                for x in prov["rows"]), name="ACC-009 Проводки", attachment_type=allure.attachment_type.TEXT)
        print(f"[ACC-009] ot_id={ot_id} lrow={lrow} lines={lines} head={head} posted={posted} prov={prov['rows']}")

    have = {k: lrow.get(k) for k in ("Наличие НДФЛ", "Наличие ИНПС", "Наличие ЕСП")}
    assert have == {"Наличие НДФЛ": "Да", "Наличие ИНПС": "Да", "Наличие ЕСП": "Да"}, f"Ro'yxat: {lrow}"
    pct = {k: lrow.get(k) for k in ("Процент НДФЛ", "Процент ИНПС", "Процент ЕСП")}
    assert pct == {"Процент НДФЛ": str(r["ndfl"]), "Процент ИНПС": str(r["inps"]), "Процент ЕСП": str(r["esp"])}, \
        f"Ro'yxat foizlari: {pct}"
    assert lines == [want_line], f"Qator: {lines}, kutilgan {want_line}"
    assert head == {"Начислено": amt, "Удержано": want_line["ndfl"]}, f"Shapka: {head}"
    assert posted == "Да", f"Проведено={posted}"
    got = sorted(x["amount"] for x in prov["rows"])
    want = sorted([amt, want_line["ndfl"], want_line["inps"], want_line["esp"]])
    assert got == want, f"Проводки {len(got)} ta: {got}, kutilgan {want}"
