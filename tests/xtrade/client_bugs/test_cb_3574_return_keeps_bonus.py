"""
TC-CB-3574 — «Доставлен» zakazdan aksiyada qatnashmagan TMC qaytarilganda aksiya bonusi qaytarilmaydi.

Jira: DEV-3574 (Customer Care, yaratilgan 11.10.2024, CLOSED) — aksiyasiz TMC qaytarilganda bonus ham qaytgan.
TC: SmartUp_QA/Regression/Test_caselar/03_Продажа/14_Возвраты/test_cases.md (COWORK-027, 16.11 Pass).
Old shart (avtotest o'zi yaratadi): TC-CB-6979 aksiyasi (Перечисление, TMS litr ≥ 7 → TMS litr 1; oxirida «Неактивный»).
Yozuv: zakaz TMS litr 7 + TMS-1 1 + bonus (810), Перечисление, ТТН `<cb_prefix>3574-<HHMMSS>` → Доставлен → отказ TMS-1 1.
"""
import allure
from playwright.sync_api import Page
from qase.pytest import qase

from tests.xtrade.client_bugs import data as D
from tests.xtrade.client_bugs._action_flow import (action_name, choose_payment, create_litr_bonus_action,
                                                   litr_order_with_bonus, ttn as make_ttn)
from tests.xtrade.client_bugs.pages.cb_action import CbAction
from tests.xtrade.client_bugs.pages.cb_order import _ROW_JS, CbOrder, num
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Возвраты")]


@qase.id(134)  # TC-CB-3574
@title("TC-CB-3574 (DEV-3574): aksiyasiz TMC qaytarilganda aksiya bonusi qaytarilmaydi")
def test_cb_3574_return_keeps_bonus(auth, page: Page, server: dict, cb_prefix: str, cb_action_cleanup: list):
    act, o = CbAction(page, server["base_url"]), CbOrder(page, server["base_url"])
    name, ttn = action_name(cb_prefix, "3574"), make_ttn(cb_prefix, "3574")
    main = page.locator("main")
    auth.switch_filial(server["default_filial"])

    with step(f"0 - Aksiya «{name}» (Перечисление, TMS litr ≥ 7 → TMS litr 1)"):
        create_litr_bonus_action(act, name, cleanup=cb_action_cleanup)

    with step(f"1 - Zakaz TMS litr 7 + TMS-1 1 + bonus, Перечисление, ТТН {ttn} → Отгружен → Доставлен; Литры 8"):
        before = o.top_deal_id()
        litr_order_with_bonus(o, name, tms1=1)
        o.to_finish()
        choose_payment(o, D.PAYMENT_TRANSFER)
        o.save(None, ttn)
        row = o.new_order(before, D.CLIENT_A_FULL)
        deal = row["deal_id"]
        assert num(row["total_amount"]) == 810, row
        o.set_status(deal, D.CLIENT_A, "Отгружен")
        o.set_status(deal, D.CLIENT_A, "Доставлен")
        assert o.selected_liters(deal, D.CLIENT_A) == 8

    with step("2 - Отказ: TMS-1 «Возврат» = 1 → «Акции» tabida bonus TMS litr «Возврат» 0"):
        o.so.open_return(deal)
        inp = main.locator(".smt-data-row").filter(has_text=D.TMS1_FULL).first.locator(
            "[data-smt-col-key=return] input").first
        inp.click(); inp.press("ControlOrMeta+A"); inp.press("Backspace"); inp.fill("1"); inp.press("Tab")
        page.wait_for_timeout(2_000)
        assert num(o.so._order_sum()) == 700, f"Сумма заказа (810 − 110): {o.so._order_sum()}"
        main.get_by_text("Акции", exact=True).first.click()
        page.wait_for_timeout(2_500)
        bonus = [r.evaluate(_ROW_JS) for r in main.locator(".smt-data-row").all()]
        allure.attach("\n".join(map(str, bonus)), name="отказ — «Акции»")
        litr = [r for r in bonus if r.get("name", "").startswith(f"{D.TMS_LITR} /")]
        assert litr and num(litr[0]["quantity"]) == 1, f"«Акции» tabida bonus TMS litr 1 yo'q: {bonus}"
        assert num(litr[0]["return"]) == 0, f"aksiyasiz TMC qaytarilganda bonus ham qaytarilmoqda: {litr[0]}"

    with step("3 - «Причина возврата» = «Обмен» → «Сохранить» → «Да» → saqlanadi"):
        o.so._pick("Причина возврата", "Обмен", exact=True)
        o.b.save()
        o.b.confirm_yes_if_any(timeout=10_000)
        page.wait_for_timeout(2_500)
        errs = [t for t in page.locator("[role=dialog]:visible").all_inner_texts() if "Ошибка" in t]
        assert not errs, f"отказ saqlanmadi: {errs}"

    with step("4 - Ro'yxat: Сумма 700, «Литры (выбранных)» 8 (7 + bonus 1 — bonus qolgan)"):
        row = o.list_row(deal, D.CLIENT_A)
        assert num(row["total_amount"]) == 700, row
        liters = o.selected_liters(deal, D.CLIENT_A)
        assert liters == 8, f"Литры (выбранных) {liters} ≠ 8 — bonus qaytarilgan"

    with step("5 - Tozalash: aksiya «Неактивный»"):
        act.deactivate(name)
