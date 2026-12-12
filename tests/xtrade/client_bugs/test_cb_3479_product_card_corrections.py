"""
TC-CB-3479 — Korrektirovka (inventarizatsiya ortiqchasi/kamomadi) harakati TMC kartasining «Корректировки» tarixida
ko'rinadi (Приход va Списание).

Jira: DEV-3479 (Customer Care, 02.10.2024, CLOSED; Smartup 5) — «Коректировка» orqali kirim TMC kartada ko'rinmagan,
boshqa kirim turlari ko'ringan.
TC: SmartUp_QA/Regression/Test_caselar/04_Справочники/01_ТМЦ/test_cases.md (COWORK-038, 22.11 Pass; 5-qadam tekshirilmagan).
Ma'lumot TC'dagidan farqli (mantiq bir xil): QA TMC o'rniga TMS-1 (`data.TMS1_PRODUCT_ID`) ning o'z kartasi
`<cb_prefix><DDMM>-3479-<HHMMSS>`: ortiqcha +1 (hujjat «…-P») va kamomad −1 (hujjat «…-M»), ikkalasi «Проведена»;
umumiy qoldiqqa ta'siri 0 (`_stocktaking.py`, TC-CB-5887 import usuli). TMS-1 kartasida hujjatlar ko'p — jadval
qatori hujjat raqami bo'yicha topiladi («Итого» yig'indisi boshqa hujjatlarni ham o'z ichiga oladi — tekshirilmaydi).
5-qadam: «Закупы» va «Остатки» tablari ochiladi va bo'sh emas (boshqa kirim turlari ko'rinadi).
Jonli (s0, 26.11.2026): «Дополнительно» → «Корректировки»: Приход/Списание, «Итого кол-во …», «Склады», jadval
(stocktaking_number, card_code, increased_quantity, decreased_quantity, status_name).
"""
import datetime

import allure
from playwright.sync_api import Page, expect
from qase.pytest import qase

from tests.xtrade.client_bugs import _stocktaking as S
from tests.xtrade.client_bugs import data as D
from tests.xtrade.client_bugs.pages.cb_order import num
from utils.base_page import BasePage
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("ТМЦ")]

CARD = "/a2/anor/mr/product/inventory_view?product_id={}"


def _corrections(b: BasePage, base: str) -> None:
    page = b.page
    b.goto_retry(base + CARD.format(D.TMS1_PRODUCT_ID))
    main = page.locator("main")
    expect(main).to_contain_text("ТМЦ (просмотр)", timeout=30_000)
    main.get_by_text("Дополнительно", exact=True).first.click()
    page.locator(".cdk-overlay-container").get_by_text("Корректировки", exact=True).first.click()
    expect(main).to_contain_text("Итого кол-во прихода", timeout=30_000)
    page.wait_for_timeout(1_500)


def _doc_row(b: BasePage, number: str) -> dict:
    page = b.page
    box = page.locator("main").get_by_placeholder("Поиск...").first
    if box.count():
        box.fill(number); box.press("Enter")
    row = page.locator("main .smt-data-row").filter(has_text=number).first
    expect(row).to_be_visible(timeout=30_000)
    return row.evaluate("r=>Object.fromEntries([...r.querySelectorAll('[data-smt-col-key]')].map(c=>"
                        "[c.getAttribute('data-smt-col-key'),c.textContent.trim()]))")


@qase.id(158)  # TC-CB-3479
@title("TC-CB-3479 (DEV-3479): inventarizatsiya ortiqchasi/kamomadi TMC kartasi «Корректировки» da ko'rinadi")
def test_cb_3479_product_card_corrections(auth, page: Page, server: dict, cb_prefix: str, tmp_path):
    b = BasePage(page)
    base = server["base_url"]
    now = datetime.datetime.now()
    card = f"{cb_prefix}{now:%d%m}-3479-{now:%H%M%S}"
    plus, minus = f"{card}-P", f"{card}-M"
    auth.switch_filial(server["default_filial"])

    with step(f"1 - Inventarizatsiya {plus}: TMS-1 karta {card} fakt 1 (+1) → «Проведена», Сумма излишков > 0"):
        S.create(b, base, plus, card, 1, tmp_path)
        S.post(b)
        r = S.list_row(b, base, plus)
        assert r["status_name"] == "Проведена" and num(r["c_income_amount"]) > 0, r

    with step(f"2 - TMS-1 kartasi → «Дополнительно» → «Корректировки»: {plus} — избытков 1, «Проведено», ombor"):
        _corrections(b, base)
        r = _doc_row(b, plus)
        allure.attach(str(r), name=plus)
        assert (r["warehouse_name"], r["card_code"], num(r["increased_quantity"]), r["status_name"]) == \
               (D.SKLAD, card, 1, "Проведено"), f"«Корректировки» qatori: {r}"
        assert "WH-Yashnobod" in page.locator("main").inner_text(), "«Склады» blokida ombor yo'q"

    with step(f"3 - Inventarizatsiya {minus}: karta {card} fakt 0 (−1) → «Проведена», Сумма недостач > 0"):
        S.create(b, base, minus, card, 0, tmp_path)
        S.post(b)
        r = S.list_row(b, base, minus)
        assert r["status_name"] == "Проведена" and num(r["c_expense_amount"]) > 0, r

    with step(f"4 - «Корректировки»: {minus} — недостач 1, «Проведено»"):
        _corrections(b, base)
        page.locator("main").get_by_text("Списание", exact=True).first.click()
        page.wait_for_timeout(2_000)
        r = _doc_row(b, minus)
        allure.attach(str(r), name=minus)
        assert (r["card_code"], num(r["decreased_quantity"]), r["status_name"]) == (card, 1, "Проведено"), \
            f"«Корректировки» qatori: {r}"

    with step("5 - Kartaning «Закупы» va «Остатки» tablari: boshqa kirim turlari ko'rinadi (qatorlar bor)"):
        for tab in ("Закупы", "Остатки"):
            t = page.locator("main [role=tab]").filter(has_text=tab).first     # smt-tabs (oddiy button emas)
            t.click()
            expect(t).to_have_attribute("aria-selected", "true", timeout=15_000)
            page.wait_for_timeout(1_500)
            rows = page.locator("main .smt-data-row")
            expect(rows.first).to_be_visible(timeout=30_000)
            allure.attach(page.locator("main").inner_text()[:3000], name=f"«{tab}»")
