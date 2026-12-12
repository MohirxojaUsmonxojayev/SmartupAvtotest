"""
TC-CB-4927 — Kirimsiz закупкада kiritilgan «Номер карточки» kirim (поступление) dan keyin ham o'z ustunida,
«Срок годности» alohida.

Jira: DEV-4927 (Customer Care, yaratilgan 04.06.2025, CLOSED) — mijozda kirimdan keyin «Номер карточки» ustuni
o'rniga «Срок годности» chiqqan.
TC: SmartUp_QA/Regression/Test_caselar/01_Склад/04_Закупки/test_cases.md (COWORK-041, 18.11 Pass).
Yozuvlar: закупка (kirimsiz, TMS maker, TMS-1 × 1, 5 000 so'm, проведено) va поступление (WH-Yashnobod, Завершено),
ikkalasining «Номер» i va karta raqami — `<cb_prefix><DDMM>-4927-<HHMMSS>`. Ombor qoldig'i TMS-1 +1.

Jonli (s0, 22.11.2026): закупка 2-qadam qatori kalitlari product_name / card / expiry_date / quantity / price
(inputlar); поступление 2-qadamida «Поиск закупки» ro'yxatidan «Счет-фактура» matni bo'yicha tanlanadi, qator
kalitlari card_code / expiry_date; поступление «(просмотр)» → «ТМЦ» tabi: card_code = «Номер карточки»,
expiry_date = «Срок годности».
"""
import datetime

import allure
from playwright.sync_api import Page, expect
from qase.pytest import qase

from tests.xtrade.client_bugs import data as D
from tests.xtrade.e2e_xarid_sotuv.pages._grid import click_row_button
from tests.xtrade.e2e_xarid_sotuv.pages.input_page import InputPage
from utils.base_page import BasePage
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Закупки")]

PURCHASE_ADD = "/a2/anor/mkw/purchase/purchase+add"
PURCHASE_LIST = "/a2/anor/mkw/purchase/purchase_list"
EXPIRY = "31.12.2027"

_ROWS_JS = ("rs=>rs.map(r=>Object.fromEntries([...r.querySelectorAll('[data-smt-col-key]')].map(c=>"
            "[c.getAttribute('data-smt-col-key'),(c.querySelector('input')?c.querySelector('input').value:c.textContent).trim()])))")
_HEADERS_JS = ("t=>Object.fromEntries([...t.querySelectorAll('smt-cell-header [data-smt-col-key], [role=columnheader][data-smt-col-key]')]"
               ".map(c=>[c.getAttribute('data-smt-col-key'),c.textContent.trim()]))")


def _rows(page: Page, scope: str = "main") -> list[dict]:
    return page.locator(f"{scope} .smt-data-row").evaluate_all(_ROWS_JS)


def _set_cell(row, key: str, value: str):
    inp = row.locator(f"[data-smt-col-key={key}] input").first
    inp.click(); inp.press("ControlOrMeta+A"); inp.fill(value); inp.press("Tab")
    row.page.wait_for_timeout(700)


def _assert_card_columns(page: Page, card: str, where: str):
    """«ТМЦ» jadvali: card_code ustuni sarlavhasi «Номер карточки» = card, expiry_date «Срок годности» = EXPIRY."""
    rows = [r for r in _rows(page) if r.get("product_name", "").startswith(f"{D.TMS1} /")]
    allure.attach(str(rows), name=f"{where} — qatorlar")
    assert len(rows) == 1, f"{where}: TMS-1 qatori {len(rows)} ta: {_rows(page)}"
    card_key = "card_code" if "card_code" in rows[0] else "card"
    assert rows[0][card_key] == card, f"{where}: «Номер карточки» = {rows[0][card_key]!r} (kutilgan {card!r}); {rows[0]}"
    assert rows[0]["expiry_date"] == EXPIRY, f"{where}: «Срок годности» = {rows[0]['expiry_date']!r}; {rows[0]}"
    headers = page.locator("main smt-data-table").first.evaluate(_HEADERS_JS)
    if headers:
        assert headers.get(card_key) == "Номер карточки" and headers.get("expiry_date") == "Срок годности", \
            f"{where}: ustun sarlavhalari almashgan: {headers}"


@qase.id(85)  # TC-CB-4927
@title("TC-CB-4927 (DEV-4927): kirimsiz закупка → поступление: «Номер карточки» va «Срок годности» o'z ustunida")
def test_cb_4927_purchase_card_number(auth, page: Page, server: dict, cb_prefix: str):
    b = BasePage(page)
    now = datetime.datetime.now()
    card = f"{cb_prefix}{now:%d%m}-4927-{now:%H%M%S}"
    base = server["base_url"]
    auth.switch_filial(server["default_filial"])

    with step(f"1 - Kirimsiz закупка: {D.SUPPLIER}, TMS-1 × 1, 5 000, «Номер карточки» {card}, «Срок годности» {EXPIRY}"):
        b.goto_retry(base + PURCHASE_ADD)
        b.expect_form_open("создани")
        expect(page.get_by_role("button", name="Далее", exact=True).first).to_be_visible(timeout=30_000)
        page.wait_for_timeout(1_500)
        sw = page.locator("main [role=switch]").first     # «С поступлением на склад» — o'chiq (kirimsiz)
        expect(sw).to_have_attribute("aria-checked", "false")
        # «Юридическое лицо» (Поставщик) — default TMS maker (jonli); 3-qadamda «Поставщик» tekshiriladi
        b.input(label="Номер счет-фактуры", value=card, expect_value=card)
        page.get_by_role("button", name="Далее", exact=True).first.click()
        row = page.locator("main .smt-data-row").first
        expect(row.locator("[data-smt-col-key=product_name] input")).to_be_visible(timeout=30_000)
        pn = row.locator("[data-smt-col-key=product_name] input")
        pn.click(); pn.fill(D.TMS1)
        opt = page.locator(".cdk-overlay-pane").last.get_by_text(D.TMS1_FULL).first
        expect(opt).to_be_visible(timeout=15_000)
        opt.click()
        page.wait_for_timeout(1_500)
        for key, value in (("card", card), ("expiry_date", EXPIRY), ("quantity", "1"), ("price", "5000")):
            _set_cell(row, key, value)
        r = _rows(page)[0]
        assert (r["card"], r["expiry_date"], r["total_amount"]) == (card, EXPIRY, "5 000"), r

    with step("2 - «Далее» → «Завершение»: «Номер» → «Провести» → «Да»"):
        page.get_by_role("button", name="Далее", exact=True).first.click()
        expect(page.get_by_role("button", name="Провести", exact=True).first).to_be_visible(timeout=30_000)
        b.input(label="Номер", value=card, expect_value=card)
        assert b.control("Поставщик").locator("input").first.input_value().startswith(D.SUPPLIER), \
            f"Поставщик: {b.control('Поставщик').inner_text()!r}"
        _assert_card_columns(page, card, "закупка 3-qadam")
        page.get_by_role("button", name="Провести", exact=True).first.click()
        b.confirm_yes_if_any(timeout=10_000)
        expect(page.get_by_role("button", name="Провести", exact=True)).to_have_count(0, timeout=60_000)
        errs = [t for t in page.locator("[role=dialog]:visible").all_inner_texts() if "Ошибка" in t]
        assert not errs, f"закупка o'tkazilmadi: {errs}"

    with step(f"3 - «Поступление ТМЦ на склад» ({D.SKLAD}) shu закупкадан, Кол-во 1 → «Завершено»"):
        ip = InputPage(page, base)
        ip.open_list(); ip.open_create()
        ip.step1_main(card, D.SKLAD)
        page.get_by_placeholder("Поиск закупки").first.click()
        b.click_option(page.locator(".cdk-overlay-pane").last.get_by_text(card).first)
        row = page.locator("main smt-data-table .smt-data-row").first
        expect(row).to_contain_text(D.TMS1_FULL, timeout=15_000)
        r = _rows(page, "main smt-data-table")[0]
        assert (r["card_code"], r["expiry_date"]) == (card, EXPIRY), f"поступление 2-qadam: {r}"
        _set_cell(row, "quantity", "1")
        ip._next()
        ip.step3_finish("Завершено")

    with step("4 - Поступление (просмотр) → «ТМЦ»: «Номер карточки» va «Срок годности» o'z ustunlarida"):
        ip.open_list()
        click_row_button(b, card, "Просмотреть", exact=True)
        b.expect_form_open("просмотр")
        page.locator("main").get_by_text("ТМЦ", exact=True).first.click()
        expect(page.locator("main .smt-data-row").first).to_be_visible(timeout=30_000)
        _assert_card_columns(page, card, "поступление (просмотр)")

    with step("5 - Закупка (просмотр) → «ТМЦ»: o'sha qiymatlar"):
        b.open_list_page(base + PURCHASE_LIST, "Создать закуп", exact=False)
        click_row_button(b, card, "Просмотреть", exact=True)
        b.expect_form_open("просмотр")
        page.locator("main").get_by_text("ТМЦ", exact=True).first.click()
        expect(page.locator("main .smt-data-row").first).to_be_visible(timeout=30_000)
        _assert_card_columns(page, card, "закупка (просмотр)")
