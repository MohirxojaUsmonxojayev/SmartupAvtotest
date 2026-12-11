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


@pytest.mark.cash_blocked  # TASK-2101: cash operation_list:table 500 (CODE-096)
@qase.id(35)  # TC-KDR-PAY-007
@title("TC-KDR-PAY-007: Выплата: Забронировать → Черновик → Забронировать → Завершить; har xodimga bitta kassa hujjati")
def test_kz_smoke_pay_007(kz_page, kz_server, kz_data, kz_employees):
    tc("TC-KDR-PAY-007")
    base = kz_server["base_url"]
    pay, cash = PaymentPage(kz_page, base), CashDocPage(kz_page, base)
    emps = kz_employees("A", "B")
    n = names(kz_data["d"], "PAY7")
    nom, amt = n["tolov1"], PAY7["tolov"]
    total = amt * len(emps)
    today = f"{datetime.date.today():%d.%m.%Y}"

    with step(f"Tayyorlash: o'tkazilgan hisob {n['hisob']} — {emps} × {PAY7['oklad']:,}"):
        BookPage(kz_page, base).create_posted_lines(SPR["oklad"]["id"], datetime.date.today().month, n["hisob"],
                                                    [(e, PAY7["oklad"]) for e in emps])
        known = {e: {d["Номер"] for d in cash.docs(e)} for e in emps}
    with step(f"2-3 - «QA_T18_Oylik»: Номер {nom}, Касса {ENV['kassa']}; 2 qator × {amt:,}, Выдано ✓, Дата выдачи bugun"):
        pay.open_header(ENV["kassa"], SPR["oylik"]["id"], nom)
        debts = {}
        for e in emps:
            r = pay.add_row(e)
            debts[e] = pay.debt(r)
            pay.set_amount(amt, r)
            pay.set_issued(today, r)
        allure.attach(f"Задолженность (assert yo'q — BUG-189): {debts}", name="zadolzhennost",
                      attachment_type=allure.attachment_type.TEXT)
    with step("4 - «Забронировать» → «Да»", expected=f"Сумма {total:,}, Статус «Забронирована», Выдано {total:,}, Осталось 0"):
        err = pay.reserve()
        if err is not None:
            raise RuntimeError(f"Tayyorlash: «Забронировать» xatosi: {err}")
        row4 = pay.list_row(nom)
    with step("5 - «Статус» → «Черновик» → «Да»", expected=f"Статус «Черновик»; amallar {DRAFT_ACTS}"):
        pay.list_status(nom, "Черновик")
        row5 = pay.list_row(nom)
        acts5 = pay.list_actions(nom)
    with step("6 - [BUG-204, QAERR-T18-022] Выдано / Осталось — faqat Allure (alohida bug-test)"):
        allure.attach(f"Черновик: Выдано={row5.get('Выдано')!r}, Осталось={row5.get('Осталось')!r}", name="BUG-204",
                      attachment_type=allure.attachment_type.TEXT)
    with step("7 - «Статус» → «Забронировано» → «Да»", expected="Статус «Забронирована»"):
        pay.list_status(nom, "Забронировано")
        row7 = pay.list_row(nom)
    with step("8 - «Статус» → «Завершено» → «Да»", expected=f"Статус «Завершена»; amallar {DONE_ACTS}"):
        pay.list_status(nom, "Завершено")
        row8 = pay.list_row(nom)
        acts8 = pay.list_actions(nom)
    with step("9 - «Проводки» + Кассовые документы",
              expected=f"har xodimga bitta «Кассовые документы: N (Расход)», {amt:,}; kassa Проведено «Да»"):
        prov = pay.transactions() if "Проводки" in acts8 else {"journals": [], "rows": [], "text": ""}
        allure.attach("\n".join(prov["journals"]) + "\n" + "\n".join(
            f"Дт {r['debit']} {r['debit_sub']} / Кт {r['credit']} {r['credit_sub']}: {r['amount']:,.0f}" for r in prov["rows"])
            + "\n(hisob raqamlari faqat ma'lumot)", name="PAY-007 Проводки", attachment_type=allure.attachment_type.TEXT)
        docs = {e: [d for d in cash.docs(e) if d["Номер"] not in known[e]] for e in emps}
        print(f"[PAY-007] row4={row4} row5={row5} acts5={acts5} row7={row7} row8={row8} acts8={acts8} "
              f"journals={prov['journals']} prov={prov['rows']} docs={docs}")

    assert (num(row4["Сумма"]), row4["Статус"], num(row4["Выдано"]), num(row4["Осталось"])) == \
        (total, "Забронирована", total, 0), f"Забронировать'dan keyin: {row4}"
    assert row5["Статус"] == "Черновик" and acts5 == DRAFT_ACTS, f"Черновик: Статус={row5['Статус']}, amallar {acts5}"
    assert row7["Статус"] == "Забронирована", f"Qayta bron: Статус={row7['Статус']}"
    assert row8["Статус"] == "Завершена" and acts8 == DONE_ACTS, f"Завершено: Статус={row8['Статус']}, amallar {acts8}"
    cash_j = [j for j in prov["journals"] if j.startswith("Кассовые документы")]
    assert len(cash_j) == len(emps) and len(set(cash_j)) == len(emps), f"Kassa jurnallari: {prov['journals']}"
    got_prov = sorted((next((e for e in emps if e in (r["debit_sub"], r["credit_sub"])), "?"), r["amount"])
                      for r in prov["rows"])
    assert got_prov == sorted((e, amt) for e in emps), f"Проводки: {got_prov}"
    for e in emps:
        assert len(docs[e]) == 1, f"{e}: yangi kassa hujjatlari {len(docs[e])} ta (1 kutilgan): {docs[e]}"
        d = docs[e][0]
        assert num(d["Сумма выдачи"]) == amt and d["Проведено"] == "Да", f"{e}: kassa hujjati {d}"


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
# CODE-014: TC-KDR-PAY-009 (kashfiyot 13.11, COWORK-009)
# ======================================================================================================================
@pytest.mark.cash_blocked  # TASK-2101: cash operation_list:table 500 (CODE-096)
@qase.id(37)  # TC-KDR-PAY-009
@title("TC-KDR-PAY-009: Nofaol (ishdan ketgan) xodimga yakuniy to'lov: to'lov va kassa hujjati")
def test_kz_smoke_pay_009(kz_page, kz_server, kz_data, kz_employee):
    tc("TC-KDR-PAY-009")
    base = kz_server["base_url"]
    pay, cash, emp_page = PaymentPage(kz_page, base), CashDocPage(kz_page, base), EmployeePage(kz_page, base)
    n = names(kz_data["d"], "PAY9")
    nom, oklad = n["tolov1"], PAY9["oklad"]
    to_pay = oklad - round(oklad * NDFL_RATE)
    today = f"{datetime.date.today():%d.%m.%Y}"

    with step(f"Tayyorlash: {kz_employee} — o'tkazilgan hisob {oklad:,} (К выплате {to_pay:,})"):
        BookPage(kz_page, base).create_posted(SPR["oklad"]["id"], datetime.date.today().month, n["hisob"],
                                              kz_employee, oklad)
        emp_id = emp_page.employee_id(kz_employee)
        before = emp_page.edit_values(emp_id)
        known = {d["Номер"] for d in cash.docs(kz_employee)}
    with step("2 - «Изменить» → Статус «Неактивный» → «Сохранить» (ro'yxat tugmasi emas — BUG-199)",
              expected="standart filtrda xodim yo'q; formada Неактивный, Табельный номер saqlangan"):
        emp_page.set_active_id(emp_id, False)
        emp_page.open()
        emp_page.search(kz_employee)      # CODE-043: javobga bog'langan
        visible = emp_page.page.locator("smt-data-table .smt-data-row").filter(has_text=kz_employee).count()
        inactive = emp_page.edit_values(emp_id)
    with step(f"3 - Выплата {nom}: «+» → nofaol {kz_employee}", expected=f"tanlanadi; Задолженность {to_pay:,}"):
        pay.open_header(ENV["kassa"], SPR["oylik"]["id"], nom)
        pay.add_row(kz_employee)
        debt = pay.debt()
    with step("4 - Сумма = Задолженность, Выдано ✓ → «Завершить»", expected="Статус «Завершена»"):
        pay.set_amount(debt)
        pay.set_issued(today)
        err = pay.complete()
        if err is not None:
            raise RuntimeError(f"Tayyorlash: «Завершить» xatosi: {err}")
        row = pay.list_row(nom)
    with step("5 - Кассовые документы", expected=f"bitta hujjat: {to_pay:,}, 6710, Проведено «Да»"):
        docs = [d for d in cash.docs(kz_employee) if d["Номер"] not in known]
        # Hisobot — faqat Allure (BUG-192). Nofaol xodim «Сотрудники» filtrida tanlanmaydi (jonli, 13.11.2026) —
        # bo'lim filtri bilan olinadi; qator bo'lmasa ham shu holat yoziladi.
        rep = ReportPage(kz_page, base)
        rep.open()
        rep.filter_departments(SPR["otdel"]["name"])
        rep_row = ReportPage.row_for(rep.generate(), kz_employee)
        allure.attach(f"{rep_row if rep_row is not None else 'xodim hisobotda yo‘q'} (nofaol xodim «Сотрудники» "
                      "filtrida tanlanmaydi)", name="hisobot (BUG-192 — assert yo'q)",
                      attachment_type=allure.attachment_type.TEXT)
    with step("6 - tozalash: Статус «Активный»", expected="Табельный номер, Отдел, Должность o'zgarmagan"):
        emp_page.set_active_id(emp_id, True)
        after = emp_page.edit_values(emp_id)
        print(f"[PAY-009] before={before} inactive={inactive} visible={visible} debt={debt} row={row} docs={docs} after={after}")

    assert visible == 0, f"Nofaol xodim standart filtrda ko'rinadi ({visible})"
    assert not inactive["active"] and inactive["Табельный номер"] == before["Табельный номер"], f"Nofaol: {inactive}"
    assert debt == to_pay, f"Задолженность {debt:,.0f}, kutilgan {to_pay:,}"
    assert row["Статус"] == "Завершена" and num(row["Выдано"]) == to_pay, f"Ro'yxat: {row}"
    assert len(docs) == 1, f"Yangi kassa hujjatlari {len(docs)} ta (1 kutilgan): {docs}"
    d = docs[0]
    assert (num(d["Сумма выдачи"]), d["Вид операции"][:4], d["Проведено"]) == (to_pay, "6710", "Да"), f"Kassa: {d}"
    assert after == {**before, "active": True}, f"Faollashtirgach: {after}, avval {before}"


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
# CODE-023: TC-KDR-PAY-011 (kashfiyot 15.11 X20, COWORK-012). TC bazada bo'lmagani uchun matn — COWORK-012 4-band va
# kashfiyot JSON («yangi_case_nomzod» 1). Hisobotdagi «Выплачено» (BUG-190) — faqat Allure.
# ======================================================================================================================
@pytest.mark.cash_blocked  # TASK-2101: cash operation_list:table 500 (CODE-096)
@qase.id(39)  # TC-KDR-PAY-011
@title("TC-KDR-PAY-011: Выдано'siz Завершена → Черновик → Выдано + Дата выдачи → Завершить: bitta kassa hujjati, "
       "Задолженность kamayadi")
def test_kz_smoke_pay_011(kz_page, kz_server, kz_data, kz_employee):
    tc("TC-KDR-PAY-011")
    base = kz_server["base_url"]
    pay, cash = PaymentPage(kz_page, base), CashDocPage(kz_page, base)
    n = names(kz_data["d"], "PAY11")
    nom, oklad, amt = n["tolov1"], PAY11["oklad"], PAY11["tolov"]
    to_pay = oklad - round(oklad * NDFL_RATE)
    today = f"{datetime.date.today():%d.%m.%Y}"

    with step(f"Tayyorlash: {kz_employee} — o'tkazilgan hisob {oklad:,} (К выплате {to_pay:,})"):
        BookPage(kz_page, base).create_posted(SPR["oklad"]["id"], datetime.date.today().month, n["hisob"],
                                              kz_employee, oklad)
        known = {d["Номер"] for d in cash.docs(kz_employee)}
    with step(f"1 - «QA_T18_Oylik»: Номер {nom}, Наличные, Касса; {kz_employee} × {amt:,}, «Выдано» YO'Q → «Завершить»",
              expected="Статус «Завершена», Выдано 0"):
        pay.open_header(ENV["kassa"], SPR["oylik"]["id"], nom)
        pay.add_row(kz_employee)
        debt0 = pay.debt()
        pay.set_amount(amt)
        err = pay.complete()
        if err is not None:
            raise RuntimeError(f"Tayyorlash: «Завершить» xatosi: {err}")
        row1 = pay.list_row(nom)
    # Kashfiyot X20 (15.11): «Выдано»siz Завершена — kassa hujjati «Нет» (yaratiladi, o'tkazilmaydi), keyin qayta
    # Завершить'da u almashtiriladi (293 → 295), dublikat yo'q. Jonli 16.11 ham shunday (0000000312 Нет → 314 Да).
    with step("2 - Кассовые документы va Задолженность",
              expected=f"o'tkazilgan (Проведено «Да») kassa hujjati yo'q; Задолженность o'zgarmagan ({debt0:,.0f})"):
        docs1 = [d for d in cash.docs(kz_employee) if d["Номер"] not in known]
        debt1 = pay.read_debt(SPR["oylik"]["id"], kz_employee)
    with step("3 - Ko'rish → «Изменить статус» → «Черновик» → «Да»", expected="Статус «Черновик»"):
        payment_id = pay.find_id(nom)
        pay.change_status(payment_id, "Черновик")
        row3 = pay.list_row(nom)
    with step(f"4 - «Изменить» → «Выдано» ✓ + Дата выдачи {today} → «Завершить» → «Да»",
              expected=f"Статус «Завершена», Выдано {amt:,}"):
        pay.open_edit(nom)
        pay.set_issued(today)
        err4 = pay.complete()
        row4 = pay.list_row(nom) if err4 is None else {}
    with step("5 - Кассовые документы va Задолженность",
              expected=f"BITTA yangi kassa hujjati ({amt:,}, Проведено «Да»); Задолженность {debt0 - amt:,.0f}"):
        docs5 = [d for d in cash.docs(kz_employee) if d["Номер"] not in known]
        debt5 = pay.read_debt(SPR["oylik"]["id"], kz_employee)
        print(f"[PAY-011] debt0={debt0} row1={row1} docs1={docs1} debt1={debt1} row3={row3} err4={err4!r} "
              f"row4={row4} docs5={docs5} debt5={debt5}")

    assert debt0 == to_pay, f"Boshlang'ich Задолженность {debt0:,.0f}, kutilgan {to_pay:,}"
    assert row1["Статус"] == "Завершена" and num(row1["Выдано"]) == 0, f"Выдано'siz Завершить: {row1}"
    assert all(d["Проведено"] == "Нет" for d in docs1), f"Выдано'siz to'lov kassa hujjatini o'tkazdi: {docs1}"
    assert debt1 == debt0, f"Выдано'siz to'lovdan keyin Задолженность {debt1:,.0f}, kutilgan o'zgarmagan {debt0:,.0f}"
    assert row3["Статус"] == "Черновик", f"Изменить статус → Черновик: {row3}"
    assert err4 is None, f"Выдано bilan qayta «Завершить» xatosi: {err4}"
    assert row4["Статус"] == "Завершена" and num(row4["Выдано"]) == amt, f"Qayta Завершить: {row4}"
    assert len(docs5) == 1, f"Kassa hujjatlari {len(docs5)} ta (1 kutilgan, dublikatsiz): {docs5}"
    d = docs5[0]
    assert num(d["Сумма выдачи"]) == amt and d["Проведено"] == "Да", f"Kassa hujjati: {d}"
    assert debt5 == debt0 - amt, f"Задолженность {debt5:,.0f}, kutilgan {debt0 - amt:,.0f}"


# ======================================================================================================================
# CODE-025: TC-KDR-PAY-012 (kashfiyot 16.11, Lead hukmi 16.11; TC bazada bo'lmagani uchun matn — Lead hukmi va kashfiyot
# JSON «yangi_case_nomzod» 3). Kassaga yakuniy ta'sir 0: Завершена → Черновик (kassa «Нет») → Удалить (kassa hujjati ham o'chadi).
# ======================================================================================================================
@pytest.mark.cash_blocked  # TASK-2101: cash operation_list:table 500 (CODE-096)
@qase.id(40)  # TC-KDR-PAY-012
@title("TC-KDR-PAY-012: Завершена to'lov → Черновик (kassa «Нет») → Удалить: kassa hujjati ham o'chadi")
def test_kz_smoke_pay_012(kz_page, kz_server, kz_data, kz_employee):
    tc("TC-KDR-PAY-012")
    base = kz_server["base_url"]
    pay, cash = PaymentPage(kz_page, base), CashDocPage(kz_page, base)
    n = names(kz_data["d"], "PAY12")
    nom, amt = n["tolov1"], PAY12["tolov"]
    today = f"{datetime.date.today():%d.%m.%Y}"

    with step(f"Tayyorlash: {kz_employee} — o'tkazilgan hisob {PAY12['oklad']:,}"):
        BookPage(kz_page, base).create_posted(SPR["oklad"]["id"], datetime.date.today().month, n["hisob"],
                                              kz_employee, PAY12["oklad"])
        known = {d["Номер"] for d in cash.docs(kz_employee)}
    with step(f"1 - Выплата {nom}: {kz_employee} × {amt:,}, Выдано ✓ → «Завершить»",
              expected=f"Статус «Завершена»; bitta kassa hujjati {amt:,}, Проведено «Да»"):
        pay.create(advance=False, oper_type_id=SPR["oylik"]["id"], nom=nom, kassa=ENV["kassa"], employee=kz_employee,
                   amount=amt, issued_date=today)
        docs1 = [d for d in cash.docs(kz_employee) if d["Номер"] not in known]
    with step("2 - ro'yxat → «Статус» → «Черновик» → «Да»",
              expected="Статус «Черновик»; kassa hujjati Проведено «Нет»; Статус menyusida «Завершено» bor, «Архив» yo'q; "
                       "amallarda «Удалить»"):
        pay.list_status(nom, "Черновик")
        row2 = pay.list_row(nom)
        docs2 = [d for d in cash.docs(kz_employee) if d["Номер"] not in known]
        menu2 = pay.status_menu(nom)
        acts2 = pay.list_actions(nom)
        allure.attach(f"Статус menyusi: {menu2}\namallar: {acts2}", name="Черновик amallari",
                      attachment_type=allure.attachment_type.TEXT)
    with step("3 - «Удалить» → «Да»", expected="to'lov ro'yxatda yo'q; kassa hujjati ham yo'q"):
        err3 = pay.delete_own_row(nom)
        docs3 = [d for d in cash.docs(kz_employee) if d["Номер"] not in known]
        print(f"[PAY-012] docs1={docs1} row2={row2.get('Статус')} docs2={docs2} menu2={menu2} acts2={acts2} "
              f"err3={err3!r} docs3={docs3}")

    assert len(docs1) == 1 and docs1[0]["Проведено"] == "Да" and num(docs1[0]["Сумма выдачи"]) == amt, \
        f"Завершить'dan keyin kassa hujjatlari: {docs1}"
    assert row2["Статус"] == "Черновик", f"Статус → Черновик: {row2}"
    assert docs2 and all(d["Проведено"] == "Нет" for d in docs2), f"Черновик'da kassa hujjati: {docs2} (kutilgan «Нет»)"
    # Kashfiyot 16.11: «Черновик'dan faqat Завершено/Удалить, Архив yo'q» — Аванс (0,5 so'm) misolida; Выплата'da
    # Черновик → Забронировано qonuniy (TC-KDR-PAY-007 5→7-qadam), shuning uchun tekshiruv: Архив yo'q, Завершено bor.
    assert "Завершено" in menu2 and "Архив" not in menu2 and "Удалить" in acts2, \
        f"Черновик: Статус menyusi {menu2}, amallar {acts2}"
    assert err3 is None, f"«Удалить» natijasi: {err3}"
    assert docs3 == [], f"To'lov o'chirilgach kassa hujjati qoldi: {docs3}"


# ======================================================================================================================
# CODE-081: TC-KDR-PAY-013 (COWORK-062, kashfiyot 22.11). Summalar kichik (data.PAY13); avans Завершена qoladi (TC tozalash).
# ======================================================================================================================
ADV_DRAFT_ACTS = ["Просмотреть", "Изменить", "Статус", "Удалить"]


@pytest.mark.cash_blocked  # TASK-2101: cash operation_list:table 500 (CODE-096)
@qase.id(41)  # TC-KDR-PAY-013
@title("TC-KDR-PAY-013: Аванс: Завершена → Черновик → Сумма o'zgartirish → Завершить; har xodimga bitta kassa hujjati, "
       "summa yangi")
def test_kz_smoke_pay_013(kz_page, kz_server, kz_data, kz_employee):
    tc("TC-KDR-PAY-013")
    base = kz_server["base_url"]
    pay, cash = PaymentPage(kz_page, base), CashDocPage(kz_page, base)
    n = names(kz_data["d"], "PAY13")
    nom, first, second = n["avans"], PAY13["first"], PAY13["second"]
    today = f"{datetime.date.today():%d.%m.%Y}"

    with step(f"Tayyorlash: {kz_employee} — o'tkazilgan hisob {PAY13['oklad']:,}"):
        BookPage(kz_page, base).create_posted(SPR["oklad"]["id"], datetime.date.today().month, n["hisob"],
                                              kz_employee, PAY13["oklad"])
        known = {d["Номер"] for d in cash.docs(kz_employee)}
    with step(f"1 - «Добавить аванс»: Номер {nom}, Касса; {kz_employee} × {first:,}, «Выдано» ✓, Дата выдачи {today}",
              expected=f"qatorda «Начислено аванса», Сумма {first:,}"):
        pay.open_header(ENV["kassa"], nom=nom, advance=True)
        pay.add_row(kz_employee)
        pay.set_amount(first)
        pay.set_issued(today)
        heads1 = [h.strip() for h in kz_page.locator("smt-table smt-cell-header").all_inner_texts()]
        amount1 = pay.amount_value()
    with step("2 - «Завершить» → «Да»", expected=f"Статус «Завершена», Сумма {first:,}"):
        err2 = pay.complete()
        if err2 is not None:
            raise RuntimeError(f"Tayyorlash: {nom} «Завершить» xatosi: {err2}")
        row2 = pay.list_row(nom)
    with step("3 - Кассовые документы", expected=f"bitta hujjat {first:,}, «4210…», Контрагент = xodim, Проведено «Да»"):
        docs3 = [d for d in cash.docs(kz_employee) if d["Номер"] not in known]
    with step("4 - ro'yxat → «Статус» → «Черновик» → «Да»", expected=f"Статус «Черновик»; amallar {ADV_DRAFT_ACTS}"):
        pay.list_status(nom, "Черновик")
        row4 = pay.list_row(nom)
        acts4 = pay.list_actions(nom)
    with step(f"5 - «Изменить» → Сумма {second:,} → «Завершить» → «Да»", expected=f"Статус «Завершена», Сумма {second:,}"):
        pay.open_edit(nom)
        pay.set_amount(second)
        pay.set_issued(today)      # Выдано ✓ saqlangan bo'lsa qayta bosilmaydi; Дата выдачи — bugun
        err5 = pay.complete()
        row5 = pay.list_row(nom) if err5 is None else {}
    with step("6 - Кассовые документы (yangilangan)",
              expected=f"BITTA hujjat {second:,}, Проведено «Да»; soni 3-qadamdagidek; {first:,} lik eski hujjat yo'q"):
        docs6 = [d for d in cash.docs(kz_employee) if d["Номер"] not in known]
        print(f"[PAY-013] heads1={heads1} amount1={amount1} row2={row2} docs3={docs3} row4={row4} acts4={acts4} "
              f"err5={err5!r} row5={row5} docs6={docs6}")

    assert "Начислено аванса" in heads1 and amount1 == first, f"Аванс qatori: ustunlar {heads1}, Сумма {amount1}"
    assert row2["Статус"] == "Завершена" and num(row2["Сумма"]) == first, f"Завершить: {row2}"
    assert len(docs3) == 1, f"Kassa hujjatlari {len(docs3)} ta (1 kutilgan): {docs3}"
    d3 = docs3[0]
    assert (num(d3["Сумма выдачи"]), d3["Вид операции"].startswith("4210"), d3["Проведено"]) == (first, True, "Да"), \
        f"Kassa hujjati (1-Завершить): {d3}"
    assert row4["Статус"] == "Черновик" and acts4 == ADV_DRAFT_ACTS, f"Черновик: {row4.get('Статус')}, amallar {acts4}"
    assert err5 is None, f"Qayta «Завершить» xatosi: {err5}"
    assert row5["Статус"] == "Завершена" and num(row5["Сумма"]) == second, f"Qayta Завершить: {row5}"
    assert len(docs6) == len(docs3), f"Kassa hujjatlari {len(docs6)} ta (dublikat?), kutilgan {len(docs3)}: {docs6}"
    d6 = docs6[0]
    assert (num(d6["Сумма выдачи"]), d6["Вид операции"].startswith("4210"), d6["Проведено"]) == (second, True, "Да"), \
        f"Kassa hujjati (qayta Завершить): {d6} (kutilgan {second:,}, 4210, Да; eski {first:,} qolmasligi kerak)"
