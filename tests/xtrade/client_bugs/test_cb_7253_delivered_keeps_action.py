"""
TC-CB-7253 — Aksiya qo'llangan zakaz «Отгружен» → «Доставлен» bo'lganda aksiya bonusi va summa o'zgarmaydi.

Jira: DEV-7253 (Customer Care, yaratilgan 12.02.2026, CLOSED) — Доставлен ga o'tganda aksiya bekor bo'lib, summa qayta
hisoblangan.
TC: SmartUp_QA/Regression/Test_caselar/04_Справочники/22_Акции/test_cases.md (COWORK-030, 16–17.11 Pass).
Old shart (avtotest o'zi yaratadi): TC-CB-6979 aksiyasi (Перечисление, TMS litr ≥ 7 → TMS litr 1; oxirida «Неактивный»).
Yozuv: zakaz TMS litr 7 + TMS-1 1 + bonus, Перечисление, ТТН `<cb_prefix>7253-<HHMMSS>` (oxirida «Доставлен»).
"""
import allure
from playwright.sync_api import Page
from qase.pytest import qase

from tests.xtrade.client_bugs import data as D
from tests.xtrade.client_bugs._action_flow import (action_name, choose_payment, create_litr_bonus_action,
                                                   litr_order_with_bonus, ttn as make_ttn)
from tests.xtrade.client_bugs.pages.cb_action import CbAction
from tests.xtrade.client_bugs.pages.cb_order import CbOrder, num
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Акции")]


@qase.id(169)  # TC-CB-7253
@title("TC-CB-7253 (DEV-7253): Отгружен → Доставлен — aksiya bonusi va summa saqlanadi")
def test_cb_7253_delivered_keeps_action(auth, page: Page, server: dict, cb_prefix: str, cb_action_cleanup: list):
    act, o = CbAction(page, server["base_url"]), CbOrder(page, server["base_url"])
    name, ttn = action_name(cb_prefix, "7253"), make_ttn(cb_prefix, "7253")
    auth.switch_filial(server["default_filial"])

    with step(f"0 - Aksiya «{name}» (Перечисление, TMS litr ≥ 7 → TMS litr 1)"):
        create_litr_bonus_action(act, name, cleanup=cb_action_cleanup)

    with step(f"1 - Zakaz: TMS litr 7 + TMS-1 1, «Получить», Перечисление, ТТН {ttn} → Сумма 810, Литры 8"):
        before = o.top_deal_id()
        litr_order_with_bonus(o, name, tms1=1)
        o.to_finish()
        choose_payment(o, D.PAYMENT_TRANSFER)
        o.save(None, ttn)
        row = o.new_order(before, D.CLIENT_A_FULL)
        deal = row["deal_id"]
        assert row["delivery_number"] == ttn and num(row["total_amount"]) == 810, row
        assert o.selected_liters(deal, D.CLIENT_A) == 8, "Литры (выбранных) ≠ 8 (7 + bonus 1)"

    with step("2 - «Изменить статус» → «Отгружен»"):
        o.set_status(deal, D.CLIENT_A, "Отгружен")

    with step("3 - «Изменить статус» → «Доставлен»"):
        o.set_status(deal, D.CLIENT_A, "Доставлен")

    with step("4 - Ro'yxat: Сумма 810, Литры (выбранных) 8; ko'rishda «Акция» tabida bonus qoladi"):
        row = o.list_row(deal, D.CLIENT_A)
        assert num(row["total_amount"]) == 810, f"Доставлен dan keyin summa o'zgardi: {row}"
        liters = o.selected_liters(deal, D.CLIENT_A)
        assert liters == 8, f"Доставлен dan keyin Литры (выбранных) {liters} ≠ 8 (bonus bekor bo'lgan?)"
        o.open_view(deal)
        page.locator("main button").filter(has_text="Акция").last.click()
        page.wait_for_timeout(2_500)
        text = page.locator("main").inner_text()
        tail = text[text.find("Код ТМЦ"):]
        assert D.TMS_LITR in tail and name in tail, f"Доставлен zakazda «Акция» tabida bonus yo'q:\n{tail[:800]}"

    with step("5 - Tozalash: aksiya «Неактивный»"):
        act.deactivate(name)
