"""
TC-CB-5042 — Закупка tahrirlangandan keyin qo'shimcha xarajat (ДР) barcha TMC'ga «Кол-во» bo'yicha qayta taqsimlanadi va
hujjatda qoladi.

Jira: DEV-5042 (Customer Care, yaratilgan 24.06.2025, CLOSED) — mijozda закупка tahrirlangach butun ДР oxirgi TMC'ga
tushgan. TC: SmartUp_QA/Regression/Test_caselar/01_Склад/04_Закупки/test_cases.md (COWORK-017, 16.11 **Fail** → BUG-215:
Jira simptomi chiqmadi, lekin tahrir formasining 3-qadamida biriktirilgan ДР yuklanmaydi va saqlashda jimgina
olib tashlanadi).
Yozuvlar: ДР (Склад → «Дополнительные расходы»), «Номер счет-фактуры» `<cb_prefix><DDMM>-5042-<HHMMSS>`, 3 000 so'm,
«Включить в себестоимость ТМЦ» ✓, «Метод распределения» «Кол-во», yandex / «Прочие операционные расходы», проведено;
закупка (kirimsiz, «Черновик», TMS maker) shu raqam bilan: TMS-1 × 1, TMS-2 × 2, TMS litr × 3 (har biri 1 000).
Har run o'z ДР'ini yaratadi: 3-qadam ro'yxati faqat qoldig'i > 0 ДР'larni ko'rsatadi (`purchase+add:extra_costs`,
filter amount > 0), Cowork ДР'i (0000000032) ishlatilmaydi.
Jonli (s0, 26.11.2026): ДР formasida «Сумма» nomi bir xil radio bor — summa `ng.form1.amount` inputi; закупка
1-qadamida «Внести дополнительные расходы» — `div[smt-checkbox]` (BasePage.checkbox ushlamaydi); ДР «Вид движения»
tanlangach `extra_cost+add:template_info` kutiladi (aks holda saqlash «corr_coa_id null» bilan yiqiladi).
26.11.2026 jonli: BUG-215 takrorlanmadi — tahrir 3-qadamida ДР yuklanadi, 375 / 1 500 / 1 125 qayta taqsimlanadi,
saqlangach qoladi. «ИТОГО» = TMC summasi + ДР (9 000; tahrirdan keyin 11 000). TC 7-qadamidagi «10 000 (7 000 + 3 000)»
— arifmetik xato (1 + 4 + 3 dona × 1 000 = 8 000). TC 4-qadamidagi «ro'yxatda Сумма 9 000»: jonli ro'yxat
«Сумма» (c_amount) = 6 000 / 8 000 — ro'yxat Сумма TC'dan farq qiladi (6 000 / 8 000), Cowork/Mokhir aniqlashtiradi.
Test TC bo'yicha 9 000 / 11 000 ni kutadi (hozir 5-qadamda yiqiladi, xfail yo'q).
"""
import datetime
import re

import allure
from playwright.sync_api import Page, expect
from qase.pytest import qase

from tests.xtrade.client_bugs import data as D
from tests.xtrade.e2e_xarid_sotuv.pages._grid import click_row_button
from utils.base_page import BasePage
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Закупки")]

DR_ADD = "/a2/anor/mkw/extra_cost+add"
PURCHASE_ADD = "/a2/anor/mkw/purchase/purchase+add"
PURCHASE_LIST = "/a2/anor/mkw/purchase/purchase_list"
DR_AMOUNT = 3_000
LINES = [(D.TMS1, D.TMS1_FULL, 1), (D.TMS2, "TMS-2 / TMS maker / Toshkent", 2),
         (D.TMS_LITR, "TMS litr / TMS maker / Toshkent", 3)]

_ROWS_JS = ("rs=>rs.map(r=>Object.fromEntries([...r.querySelectorAll('[data-smt-col-key]')].map(c=>"
            "[c.getAttribute('data-smt-col-key'),(c.querySelector('input')?c.querySelector('input').value:c.textContent).trim()])))")


_ROW_JS1 = ("r=>Object.fromEntries([...r.querySelectorAll('[data-smt-col-key]')].map(c=>[c.getAttribute('data-smt-col-key'),"
            "c.textContent.trim()]))")


def _rows(page: Page, scope: str = "main") -> list[dict]:
    return page.locator(f"{scope} .smt-data-row").evaluate_all(_ROWS_JS)


def _num(s: str) -> float:
    return float((s or "0").replace(" ", "").replace(" ", "").replace(",", ".") or 0)


def _set_cell(row, key: str, value: str):
    inp = row.locator(f"[data-smt-col-key={key}] input").first
    inp.click(); inp.press("ControlOrMeta+A"); inp.fill(value); inp.press("Tab")
    row.page.wait_for_timeout(700)


def _next(page: Page):
    page.get_by_role("button", name="Далее", exact=True).first.click()
    page.wait_for_timeout(2_000)


def _create_dr(b: BasePage, base: str, invoice: str) -> str:
    """ДР yaratib o'tkazadi; «Номер» (avtomatik) ni saqlash javobidan qaytaradi."""
    page = b.page
    b.goto_retry(base + DR_ADD)
    b.expect_form_open("создани")
    page.get_by_role("button", name="Провести", exact=True).first.wait_for(timeout=30_000)
    page.wait_for_timeout(1_500)
    page.locator("main [role=switch]").first.click()                 # «Включить в себестоимость ТМЦ»
    radio = page.locator("main label[smt-radio][name=distribution_method]").filter(has_text="Кол-во").first
    radio.click()
    expect(page.locator("main input[name=distribution_method][value=Q]")).to_have_attribute("aria-checked", "true")
    b.input(label="Номер счет-фактуры", value=invoice, expect_value=invoice)
    amount = page.locator("main input[name='ng.form1.amount']")
    amount.click(); amount.fill(str(DR_AMOUNT)); amount.press("Tab")
    b.select("Статья расходов", "yandex")
    with page.expect_response(lambda r: "extra_cost+add:template_info" in r.url, timeout=30_000) as ti:
        b.select("Вид движения", "Прочие операционные расходы")
    assert ti.value.ok, f"«Вид движения» shabloni yuklanmadi: {ti.value.status}"
    page.wait_for_timeout(1_000)
    with page.expect_response(lambda r: "extra_cost+add$post" in r.url, timeout=60_000) as pi:
        page.get_by_role("button", name="Провести", exact=True).first.click()
        b.confirm_yes_if_any(timeout=10_000)
    assert pi.value.ok, f"ДР saqlanmadi: {pi.value.status} {pi.value.text()[:300]}"
    dr_id = pi.value.json().get("extra_cost_id")
    assert dr_id, f"ДР javobida extra_cost_id yo'q: {pi.value.text()[:300]}"
    return str(dr_id)


def _pick_dr(b: BasePage, dr_id: str) -> str:
    """3-qadam: «Поиск дополнительного расхода» → ИД bo'yicha raqamni javobdan topib, shu variantni tanlaydi."""
    page = b.page
    with page.expect_response(lambda r: ":extra_costs" in r.url, timeout=30_000) as ri:
        page.get_by_placeholder("Поиск дополнительного расхода").first.click()
    data = ri.value.json()["data"]
    num = next((r[3] for r in data if r[0] == dr_id), None)
    assert num, f"ДР {dr_id} 3-qadam ro'yxatida yo'q: {data[:5]}"
    # ДР ma'lumoti serverdan keladi (12.12 S0: 5.4 s) — javobsiz «Распределить» hammaga 0 qo'yadi.
    with page.expect_response(lambda r: "purchase+add:load_extra_cost" in r.url, timeout=60_000) as li:
        b.click_option(page.locator(".cdk-overlay-pane").last.get_by_text(num, exact=True).first)
    assert li.value.ok, f"ДР {num} yuklanmadi: {li.value.status}"
    page.wait_for_timeout(1_500)
    return num


def _distribution(page: Page, dr_id: str) -> dict:
    """3-qadam pastki jadvali: {TMC nomi: (Кол-во, «Распределение…» = extra_cost_<ИД>)}."""
    out = {r["product_name"].split(" /")[0]: (_num(r["quantity"]), _num(r.get(f"extra_cost_{dr_id}")))
           for r in _rows(page) if r.get("product_name")}
    allure.attach(str(out), name="Распределение ДР")
    return out


def _dr_rows(page: Page) -> list[dict]:
    """3-qadam / ko'rish «Дополнительные расходы» jadvali qatorlari (extra_cost_number bor qatorlar)."""
    return [r for r in _rows(page) if r.get("extra_cost_number")]


def _save(b: BasePage):
    page = b.page
    page.get_by_role("button", name="Сохранить", exact=True).first.click()
    b.confirm_yes_if_any(timeout=10_000)
    expect(page.get_by_role("button", name="Сохранить", exact=True)).to_have_count(0, timeout=60_000)
    errs = [t for t in page.locator("[role=dialog]:visible").all_inner_texts() if "Ошибка" in t]
    assert not errs, f"закупка saqlanmadi: {errs}"


def _view_extra_costs(b: BasePage, base: str, invoice: str) -> tuple[dict, list[dict]]:
    """Ro'yxat qatori (status, summa) va «Просмотреть» → «Дополнительные расходы» qatorlari."""
    page = b.page
    b.open_list_page(base + PURCHASE_LIST, "Создать закуп", exact=False)
    lr = page.locator("main .smt-data-row").filter(has_text=invoice).first
    expect(lr).to_be_visible(timeout=30_000)
    row = lr.evaluate(_ROW_JS1)
    allure.attach(str(row), name="закупка (ro'yxat)")
    click_row_button(b, invoice, "Просмотреть", exact=True)
    b.expect_form_open("просмотр")
    page.locator("main").get_by_text("Дополнительные расходы", exact=True).first.click()
    expect(page.locator("main .smt-data-row").or_(page.get_by_text("Нет результатов")).first).to_be_visible(timeout=30_000)
    page.wait_for_timeout(1_500)
    drs = _dr_rows(page)
    allure.attach(str(drs), name="Закупка (просмотр) — Дополнительные расходы")
    return row, drs


def _itogo(b: BasePage) -> float:
    return _num(b.control("ИТОГО").locator("input").first.input_value())


@qase.id(84)  # TC-CB-5042
@title("TC-CB-5042 (DEV-5042): закупка tahririda ДР saqlanadi va «Кол-во» bo'yicha qayta taqsimlanadi")
def test_cb_5042_purchase_edit_keeps_extra_cost(auth, page: Page, server: dict, cb_prefix: str):
    b = BasePage(page)
    base = server["base_url"]
    now = datetime.datetime.now()
    invoice = f"{cb_prefix}{now:%d%m}-5042-{now:%H%M%S}"
    auth.switch_filial(server["default_filial"])

    with step(f"0 - Old shart: ДР «{invoice}» {DR_AMOUNT}, «Кол-во», себестоимость ✓ → «Провести»"):
        dr_id = _create_dr(b, base, invoice)

    with step(f"1-2 - «Создать закуп»: {D.SUPPLIER}, «{invoice}», ДР ✓, kirimsiz; TMS-1 × 1, TMS-2 × 2, TMS litr × 3 (1 000)"):
        b.goto_retry(base + PURCHASE_ADD)
        b.expect_form_open("создани")
        expect(page.get_by_role("button", name="Далее", exact=True).first).to_be_visible(timeout=30_000)
        page.wait_for_timeout(1_500)
        expect(page.locator("main [role=switch]").first).to_have_attribute("aria-checked", "false")
        b.input(label="Номер счет-фактуры", value=invoice, expect_value=invoice)
        cbx = page.locator("main").get_by_text("Внести дополнительные расходы", exact=True).first \
            .locator("xpath=following-sibling::*[@smt-checkbox][1]")
        cbx.click()
        expect(cbx.locator("input[type=checkbox]")).to_be_checked()
        _next(page)
        for i, (name, full, qty) in enumerate(LINES):
            row = page.locator("main .smt-data-row").nth(i)
            pn = row.locator("[data-smt-col-key=product_name] input")
            expect(pn).to_be_visible(timeout=30_000)
            pn.click(); pn.fill(name)
            b.click_option(page.locator(".cdk-overlay-pane").last.get_by_text(full).first)
            page.wait_for_timeout(1_500)
            _set_cell(row, "quantity", str(qty)); _set_cell(row, "price", "1000")
        _next(page)
        expect(page.get_by_placeholder("Поиск дополнительного расхода").first).to_be_visible(timeout=30_000)

    with step("3 - ДР tanlanadi → «Распределить расходы по ТМЦ»: 500 / 1 000 / 1 500"):
        dr_num = _pick_dr(b, dr_id)
        page.get_by_role("button", name="Распределить расходы по ТМЦ").first.click()
        page.wait_for_timeout(2_000)
        dist = _distribution(page, dr_id)
        assert {k: v[1] for k, v in dist.items()} == {D.TMS1: 500, D.TMS2: 1_000, D.TMS_LITR: 1_500}, \
            f"ДР {dr_num} «Кол-во» bo'yicha taqsimlanmadi: {dist}"

    with step(f"4 - «Далее» → «Номер» {invoice}, Статус «Черновик»: ИТОГО 9 000 → «Сохранить» → «Да»"):
        _next(page)
        expect(page.get_by_role("button", name="Сохранить", exact=True).first).to_be_visible(timeout=30_000)
        b.input(label="Номер", value=invoice, expect_value=invoice)
        b.select("Статус", "Черновик")
        assert _itogo(b) == 6_000 + DR_AMOUNT, f"4-qadam ИТОГО = {_itogo(b)} (kutilgan 9 000 = 6 000 + ДР 3 000)"
        _save(b)

    with step(f"5 - Ro'yxatda «Черновик», «Сумма» 9 000; «Просмотреть» → «Дополнительные расходы»: ДР {dr_num}, 3 000"):
        row, drs = _view_extra_costs(b, base, invoice)
        assert row.get("status_name") == "Черновик", f"закупка statusi: {row}"
        assert [(r["extra_cost_number"], _num(r["amount"])) for r in drs] == [(dr_num, DR_AMOUNT)], \
            f"saqlangan закупкада ДР: {drs} (kutilgan {dr_num}, 3 000)"
        assert _num(row.get("c_amount")) == 6_000 + DR_AMOUNT, \
            f"TC 4-qadam: ro'yxatda «Сумма» = {row.get('c_amount')} (kutilgan 9 000 = 6 000 + ДР 3 000): {row}"

    with step("6 - «Изменить» → «Далее» → TMS-2 Кол-во 2 → 4 → «Далее»: ДР tanlangan, 375 / 1 500 / 1 125"):
        b.open_list_page(base + PURCHASE_LIST, "Создать закуп", exact=False)
        click_row_button(b, invoice, "Изменить", exact=True)
        expect(page.get_by_role("button", name="Далее", exact=True).first).to_be_visible(timeout=30_000)
        page.wait_for_timeout(1_500)
        _next(page)
        row = page.locator("main .smt-data-row").nth(1)
        expect(row.locator("[data-smt-col-key=product_name] input")).to_have_value(re.compile(r"^TMS-2 /"),
                                                                                   timeout=30_000)
        _set_cell(row, "quantity", "4")
        _next(page)
        expect(page.get_by_placeholder("Поиск дополнительного расхода").first).to_be_visible(timeout=30_000)
        page.wait_for_timeout(2_000)
        drs = _dr_rows(page)
        allure.attach(str(drs), name="tahrir 3-qadam — ДР")
        assert [r["extra_cost_number"] for r in drs] == [dr_num], \
            f"tahrir 3-qadamida biriktirilgan ДР {dr_num} yuklanmadi (BUG-215 simptomi): {drs}"
        dist = _distribution(page, dr_id)
        assert dist == {D.TMS1: (1, 375), D.TMS2: (4, 1_500), D.TMS_LITR: (3, 1_125)}, \
            f"tahrirdan keyin ДР qayta taqsimlanmadi (DEV-5042: hammasi oxirgi TMC'ga?): {dist}"

    with step("7 - «Далее» → ИТОГО 11 000 (8 000 + 3 000) → «Сохранить» → «Да»"):
        _next(page)
        expect(page.get_by_role("button", name="Сохранить", exact=True).first).to_be_visible(timeout=30_000)
        assert _itogo(b) == 8_000 + DR_AMOUNT, f"7-qadam ИТОГО = {_itogo(b)} (kutilgan 11 000 = 8 000 + ДР 3 000)"
        _save(b)

    with step(f"8 - Ro'yxatda «Сумма» 11 000; «Просмотреть» → «Дополнительные расходы»: ДР {dr_num} 3 000 qoladi"):
        row, drs = _view_extra_costs(b, base, invoice)
        assert [(r["extra_cost_number"], _num(r["amount"])) for r in drs] == [(dr_num, DR_AMOUNT)], \
            f"tahrirdan keyin закупкада ДР yo'qoldi yoki o'zgardi (BUG-215): {drs}"
        assert _num(row.get("c_amount")) == 8_000 + DR_AMOUNT, \
            f"ro'yxatda «Сумма» = {row.get('c_amount')} (kutilgan 11 000 = 8 000 + ДР 3 000): {row}"
