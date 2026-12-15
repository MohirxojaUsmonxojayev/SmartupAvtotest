"""
Smoke — Выплаты (TC-KDR-PAY-002…006; COWORK-005: 002/006 mos, 003/004/005 eskirgan).
Создать menyusi ma'lumotga bog'liq — kamida qidiruv maydoni + «Naqd1».
CODE-013: PAY-002 «Завершена» qatorni tanlaydi; PAY-007/008 — o'z xodimlari, to'lovlar kichik (data.PAY7/PAY8).
Задолженность PAY-007 da assert qilinmaydi (BUG-189 bilan aralashmasin); PAY-008 — yangi xodim (avanssiz), BUG-189/190
holatlari yo'q.
"""
import datetime

import allure
import pytest
from qase.pytest import qase

from utils.step import step, title

from ..data import ENV, NDFL_RATE, PAY7, PAY8, PAY9, PAY11, PAY12, PAY13, SPR, SUM, names
from ..pages.book_page import BookPage
from ..pages.cash_doc_page import CashDocPage
from ..pages.employee_page import EmployeePage
from ..pages.kz_base_page import num
from ..pages.payment_page import PaymentPage
from ..pages.report_page import ReportPage
from ._common import missing, tc

VIEW = ["Дата", "Дата брони", "Номер", "ИД", "Статус", "Тип выплаты", "Отдел", "Валюта", "Касса", "Расчетный счет",
        "Оплачено", "Оплачено в базовой валюте", "Осталось оплатить", "Осталось оплатить в базовой валюте", "Примечание",
        "Создал", "Изменил", "Дата создания", "Дата последнего изменения"]
TAB_COLS = {
    "Сотрудники": ["Сотрудник", "Сумма выдачи", "Сумма выдачи в базовой валюте", "Дата выдачи", "Выдано", "Примечание"],
    "История изменений": ["Дата и время события", "Пользователь", "Событие", "Тип оплаты", "Валюта", "Статус"],
}


def _menu(pay: PaymentPage):
    pay.open()
    pay.b.click_button("Создать")
    kz = pay.page
    pane = kz.locator(".cdk-overlay-pane:visible").last
    pane.wait_for(state="visible", timeout=15_000)
    pay.settle()      # CODE-043: 1,5 + 1 s o'rniga — menyu bandlari so'rovi
    return pane, [t.strip() for t in pane.inner_text().split("\n") if t.strip()]


def _first_completed_row(kz_page):
    """Ro'yxatning joriy sahifasidagi birinchi «Завершена» qatori (yo'q bo'lsa None) va uning Номер'i."""
    headers = [h.strip() for h in kz_page.locator("smt-data-table smt-cell-header").all_inner_texts()][1:]
    for r in kz_page.locator("smt-data-table .smt-data-row").all():
        row = dict(zip(headers, [c.strip() for c in r.locator("div.smt-cell").all_inner_texts()]))
        if row.get("Статус") == "Завершена":
            return r, row.get("Номер", "")
    return None, None


@qase.id(30)  # TC-KDR-PAY-002
@title("TC-KDR-PAY-002: Qator bosilganda amal tugmalari chiqadi («Завершена» qator)")
def test_kz_smoke_pay_002(kz_page, kz_server, kz_data, request):
    """Old shart (13.11.2026 COWORK-008): «Завершена» holatidagi qator tanlanadi; ro'yxatda yo'q bo'lsa —
    o'z to'lovi (Выдано siz, kassa sarfi yo'q) yaratilib «Завершить» qilinadi. Kutilgan tugmalar o'zgarmaydi."""
    tc("TC-KDR-PAY-002")
    base = kz_server["base_url"]
    pay = PaymentPage(kz_page, base)
    with step("Old shart: ro'yxatda «Завершена» qator"):
        pay.open()
        row, nom = _first_completed_row(kz_page)
        if row is None:
            emp = request.getfixturevalue("kz_employee")
            n = names(kz_data["d"], "PAY2")
            BookPage(kz_page, base).create_posted(SPR["oklad"]["id"], datetime.date.today().month, n["hisob"], emp,
                                                  SUM["oklad"])
            pay.create(advance=False, oper_type_id=SPR["oylik"]["id"], nom=n["tolov2"], kassa=ENV["kassa"],
                       employee=emp, amount=SUM["tolov2"], issued_date=None)
            pay.open()
            pay.search(n["tolov2"])      # CODE-043: javobga bog'langan
            row, nom = _first_completed_row(kz_page)
            if row is None:
                raise RuntimeError(f"Tayyorlash: o'z to'lovi {n['tolov2']} «Завершена» qatori ro'yxatda yo'q")
    with step(f"1-2 - Выплаты → «Завершена» qator ({nom})", expected="Просмотреть, Статус, Проводки"):
        acts = pay.row_actions(row)
    assert acts == ["Просмотреть", "Статус", "Проводки"], f"Amallar ({nom}, Завершена): {acts}"


@qase.id(31)  # TC-KDR-PAY-003
@title("TC-KDR-PAY-003: Ko'rish sahifasi: maydonlar va tablar")
def test_kz_smoke_pay_003(kz_page, kz_server, kz_data):
    tc("TC-KDR-PAY-003")
    pay = PaymentPage(kz_page, kz_server["base_url"])
    nom = names(kz_data["d"], "PAY3")["tolov1"]
    # CODE-056: «birinchi qator» filialdagi mavjud to'lovga tayanardi (yangi filialda ro'yxat bo'sh) → o'z QA to'lovi.
    with step(f"Tayyorlash: «QA_T18_Oylik» {nom}, Касса {ENV['kassa']}, xodimsiz → «Сохранить»", expected="Черновик, 0 so'm"):
        pay.open_header(ENV["kassa"], SPR["oylik"]["id"], nom)
        err = pay.save()
        if err is not None:
            raise RuntimeError(f"Tayyorlash: {nom} saqlanmadi: {err}")
    with step(f"1 - {nom} qatori → «Просмотреть»"):
        pay.open()
        pay.select_list_row(nom)
        pay.b.click_button("Просмотреть")
        kz_page.wait_for_url("**/payment_view**", timeout=30_000)
        kz_page.locator("main [role=tab]").first.wait_for(timeout=30_000)
        kz_page.wait_for_timeout(1_500)
    with step("2 - Maydonlar", expected=", ".join(VIEW)):
        miss = missing(VIEW, pay.form_labels())
    got = {}
    with step("3 - Tablar: Сотрудники / Задачи / История изменений"):
        for tab in ("Сотрудники", "Задачи", "История изменений"):
            kz_page.get_by_role("tab", name=tab, exact=True).first.click()
            pay.settle()      # CODE-043: 2 s o'rniga — tab ma'lumoti so'rovlari
            got[tab] = {"err": pay.error_dialog_text(),
                        "cols": [h.strip() for h in kz_page.locator("main smt-cell-header:visible").all_inner_texts() if h.strip()],
                        "btn": [b.strip() for b in kz_page.locator("main button:visible, main [role=tab]:visible").all_inner_texts()]}
        print(f"[PAY-003] {got}")
    assert not miss, f"Ko'rishda yo'q: {miss}"
    assert not any(v["err"] for v in got.values()), f"Tab xatolari: {got}"
    for tab, cols in TAB_COLS.items():
        assert not missing(cols, got[tab]["cols"]), f"{tab}: ustunlar {got[tab]['cols']}, kutilgan {cols}"
    assert {"Создать задачу", "Открытые", "Закрытые"} <= set(got["Задачи"]["btn"]), f"Задачи: {got['Задачи']['btn']}"


@qase.id(32)  # TC-KDR-PAY-004
@title("TC-KDR-PAY-004: «Создать» menyusi variantlari (qidiruv + Виды выплат, Naqd1 bor)")
def test_kz_smoke_pay_004(kz_page, kz_server):
    tc("TC-KDR-PAY-004")
    with step("1 - «Создать»", expected="qidiruv maydoni + ro'yxat, ichida Naqd1"):
        pane, items = _menu(PaymentPage(kz_page, kz_server["base_url"]))
        search = pane.locator("input").count()
        print(f"[PAY-004] qidiruv={search}, {items}")
    assert search >= 1, "Menyuda qidiruv maydoni yo'q"
    assert "Naqd1" in items, f"Menyu: {items}"


@qase.id(33)  # TC-KDR-PAY-005
@title("TC-KDR-PAY-005: Validatsiya: «Касса» siz saqlash (Naqd1)")
def test_kz_smoke_pay_005(kz_page, kz_server):
    tc("TC-KDR-PAY-005")
    pay = PaymentPage(kz_page, kz_server["base_url"])
    today = f"{datetime.date.today():%d.%m.%Y}"
    pane, items = _menu(pay)
    with step("1 - «Naqd1»", expected="«Naqd1 (создание)»: Сохранить/Забронировать/Завершить/Закрыть; sanalar bugun; "
                                       "Узбекский сум; Наличные; Касса bo'sh"):
        pane.get_by_text("Naqd1", exact=True).first.click()
        pay.b.expect_form_open("Naqd1")
        kz_page.wait_for_timeout(2_000)
        title_ = kz_page.title()
        buttons = [b.strip() for b in kz_page.locator("main button:visible").all_inner_texts() if b.strip()]
        vals = {k: pay.view_value(k) for k in ("Дата выдачи", "Дата брони", "Валюта", "Касса")}
        cash_checked = kz_page.locator("smt-control").filter(has_text="Тип ведомости").locator(
            "label").filter(has_text="Наличные").locator("input[type=radio]").first.is_checked()
        print(f"[PAY-005] {title_} {buttons} {vals} Наличные={cash_checked}")
    url = kz_page.url
    with step("2 - «Сохранить»", expected="«Касса *» qizil; yozuv yaratilmaydi"):
        pay.b.click_button("Сохранить")
        kz_page.wait_for_timeout(1_500)
        red = pay.red_fields()
        dialogs = kz_page.locator("[role=dialog]:visible").count()
    assert title_.startswith("Naqd1 (создание)"), f"Sarlavha: {title_}"
    assert not missing(["Сохранить", "Забронировать", "Завершить", "Закрыть"], buttons), f"Tugmalar: {buttons}"
    assert vals == {"Дата выдачи": today, "Дата брони": today, "Валюта": "Узбекский сум", "Касса": ""}, f"Qiymatlar: {vals}"
    assert cash_checked, "Тип ведомости ≠ Наличные"
    assert "Касса *" in red and dialogs == 0 and kz_page.url == url, f"qizil={red}, dialog={dialogs}, url={kz_page.url}"


@qase.id(34)  # TC-KDR-PAY-006
@title("TC-KDR-PAY-006: «Добавить аванс» formasi ochiladi va yopiladi")
def test_kz_smoke_pay_006(kz_page, kz_server):
    tc("TC-KDR-PAY-006")
    pay = PaymentPage(kz_page, kz_server["base_url"])
    with step("1 - «Добавить аванс»", expected="«Авансовый расчет (создание)»"):
        pay.open()
        pay.b.click_button("Добавить аванс")
        pay.b.expect_form_open("Авансовый расчет")
        title_ = kz_page.title()
    with step("2 - «Закрыть»", expected="xato oynasi yo'q"):
        pay.b.click_button("Закрыть")
        kz_page.wait_for_timeout(1_500)
        err = pay.error_dialog_text()
    assert "Авансовый расчет" in title_, title_
    assert err is None, f"Xato: {err}"


# ======================================================================================================================
# CODE-013: TC-KDR-PAY-007 / 008 (kashfiyot 12.11, COWORK-008; matn — Test_caselar_json_hammasi.json)
# ======================================================================================================================
DONE_ACTS = ["Просмотреть", "Статус", "Проводки"]
DRAFT_ACTS = ["Просмотреть", "Изменить", "Статус", "Удалить"]


@qase.id(36)  # TC-KDR-PAY-008
@title("TC-KDR-PAY-008: Qisman to'lov: Задолженность ↔ Отчёт «Сальдо на конец» (yangi xodim)")
def test_kz_smoke_pay_008(kz_page, kz_server, kz_data, kz_employee):
    tc("TC-KDR-PAY-008")
    base = kz_server["base_url"]
    pay, report = PaymentPage(kz_page, base), ReportPage(kz_page, base)
    n = names(kz_data["d"], "PAY8")
    nom, oklad, amt = n["tolov1"], PAY8["oklad"], PAY8["tolov"]
    ndfl = round(oklad * NDFL_RATE)
    to_pay = oklad - ndfl
    saldo = to_pay - amt
    today = f"{datetime.date.today():%d.%m.%Y}"

    with step(f"Tayyorlash: yangi xodim {kz_employee}, o'tkazilgan hisob {oklad:,} (К выплате {to_pay:,})"):
        BookPage(kz_page, base).create_posted(SPR["oklad"]["id"], datetime.date.today().month, n["hisob"],
                                              kz_employee, oklad)
    with step(f"2 - «QA_T18_Oylik»: Номер {nom}, Касса, «+» → {kz_employee}", expected=f"Задолженность = {to_pay:,}"):
        pay.open_header(ENV["kassa"], SPR["oylik"]["id"], nom)
        pay.add_row(kz_employee)
        debt2 = pay.debt()
    with step(f"3 - Сумма {amt:,}, Выдано ✓ → «Завершить»", expected=f"Статус «Завершена», Выдано {amt:,}"):
        pay.set_amount(amt)
        pay.set_issued(today)
        err = pay.complete()
        if err is not None:
            raise RuntimeError(f"Tayyorlash: «Завершить» xatosi: {err}")
        row3 = pay.list_row(nom)
    with step("4 - Отчёт (joriy oy, shu xodim)",
              expected=f"Начислено {oklad:,}, Удержано {ndfl:,}, Выплачено {amt:,}, Сальдо на конец {saldo:,}"):
        report.open()
        report.filter_employees(kz_employee)
        rep = ReportPage.row_for(report.generate(), kz_employee)
        if rep is None:
            raise RuntimeError(f"Hisobotda {kz_employee} qatori yo'q")
        allure.attach(str(rep), name="hisobot_qatori", attachment_type=allure.attachment_type.TEXT)
        got = {k: round(num(rep[c]), 2) for k, c in (("nachisl", "НАЧИСЛЕНО / ИТОГО НАЧИСЛЕНИЯ"),
                                                     ("uderzh", "УДЕРЖАНО / ИТОГО УДЕРЖАНИЯ"),
                                                     ("vyplat", "ВЫПЛАЧЕНО / ИТОГО ВЫПЛАТЫ"),
                                                     ("saldo", "САЛЬДО НА КОНЕЦ"))}
    with step(f"5 - Yangi Выплата formasida {kz_employee} (saqlanmaydi)", expected=f"Задолженность = {saldo:,} = Сальдо"):
        pay.open_add(SPR["oylik"]["id"])
        pay.add_row(kz_employee)
        debt5 = pay.debt()
        pay.b.click_button("Закрыть")
        kz_page.wait_for_timeout(1_000)
        print(f"[PAY-008] debt2={debt2} row3={row3} report={got} debt5={debt5}")

    assert debt2 == to_pay, f"Задолженность (to'lovdan oldin) {debt2:,.0f}, kutilgan К выплате {to_pay:,}"
    assert row3["Статус"] == "Завершена" and num(row3["Выдано"]) == amt, f"Ro'yxat: {row3}"
    want = {"nachisl": oklad, "uderzh": ndfl, "vyplat": amt, "saldo": saldo}
    assert got == want, f"Hisobot {got}, kutilgan {want} (Сальдо = К выплате − to'langan)"
    assert debt5 == saldo == got["saldo"], f"Задолженность {debt5:,.0f}, Сальдо на конец {got['saldo']:,.0f}, kutilgan {saldo:,}"


# ======================================================================================================================
# CODE-018: TC-KDR-PAY-010 (kashfiyot 14.11, COWORK-010). Ro'yxat yo'li («Статус → Завершено») — QAERR-T18-027 (BUG-209).
# ======================================================================================================================
NO_EMPLOYEE = "Должен быть хотя бы один сотрудник"


@qase.id(38)  # TC-KDR-PAY-010
@title("TC-KDR-PAY-010: Xodimsiz Выплата — formadagi «Завершить» «Должен быть хотя бы один сотрудник» bilan bloklanadi")
def test_kz_smoke_pay_010(kz_page, kz_server, kz_data):
    tc("TC-KDR-PAY-010")
    pay = PaymentPage(kz_page, kz_server["base_url"])
    nom = names(kz_data["d"], "P10")["tolov1"]
    with step(f"1 - «QA_T18_Oylik»: Номер {nom}, Касса {ENV['kassa']}; xodim qatori qo'shilmaydi"):
        pay.open_header(ENV["kassa"], SPR["oylik"]["id"], nom)
        rows = kz_page.locator("smt-table input").count() - 1   # 0-input — «Выдано» sarlavha checkbox'i
    with step("2 - «Завершить»", expected=f"xato «{NO_EMPLOYEE}»; hujjat yakunlanmaydi"):
        err = pay.complete()
        print(f"[PAY-010] qator inputlari={rows} err={err!r}")
    assert rows <= 0, f"Jadvalda qator bor ({rows} input) — xodimsiz holat emas"
    assert err is not None and NO_EMPLOYEE in err, f"«Завершить» natijasi: {err!r} (kutilgan «{NO_EMPLOYEE}»)"


# ======================================================================================================================
# CODE-081: TC-KDR-PAY-013 (COWORK-062, kashfiyot 22.11). Summalar kichik (data.PAY13); avans Завершена qoladi (TC tozalash).
# ======================================================================================================================
ADV_DRAFT_ACTS = ["Просмотреть", "Изменить", "Статус", "Удалить"]
