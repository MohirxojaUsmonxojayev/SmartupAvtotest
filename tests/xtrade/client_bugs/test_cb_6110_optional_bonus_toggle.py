"""
TC-CB-6110 — «Обязательная» = «Нет» aksiyada «Получить» tumbleri yoqilsa bonus zakazga qo'shiladi va saqlanadi.

Jira: DEV-6110 (Customer Care, yaratilgan 31.10.2025, CLOSED) — mijozda (veb) majburiy bo'lmagan aksiya tumbleri
yoqilganda aksiya tanlanmagan va ishlamagan.
TC: SmartUp_QA/Regression/Test_caselar/03_Продажа/11_Заказы/test_cases.md (COWORK-031, 17.11 Pass).
Yozuvlar: aksiya `<cb_prefix><DDMM>-6110-<HHMMSS>` (TC-CB-3447 sharti, Обязательная Нет; oxirida «Неактивный»),
zakaz ТТН `<cb_prefix>6110-<HHMMSS>`.
"""
import allure
from playwright.sync_api import Page, expect
from qase.pytest import qase

from tests.xtrade.client_bugs import data as D
from tests.xtrade.client_bugs._action_flow import action_name, create_tms1_bonus_action, start_order, ttn
from tests.xtrade.client_bugs.pages.cb_action import CbAction
from tests.xtrade.client_bugs.pages.cb_order import CbOrder, num
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Акции")]


@qase.id(116)  # TC-CB-6110
@title("TC-CB-6110 (DEV-6110): nomajburiy aksiya — «Получить» yoqilsa bonus saqlanadi")
def test_cb_6110_optional_bonus_toggle(auth, page: Page, server: dict, cb_prefix: str, cb_action_cleanup: list):
    act, o = CbAction(page, server["base_url"]), CbOrder(page, server["base_url"])
    name, ttn_value = action_name(cb_prefix, "6110"), ttn(cb_prefix, "6110")
    main = page.locator("main")
    auth.switch_filial(server["default_filial"])

    with step(f"0 - Aksiya «{name}»: Обязательная Нет, TMS-1 ≥ 5 → TMS-1 × 1, «Активный»"):
        create_tms1_bonus_action(act, name, mandatory=False, cleanup=cb_action_cleanup)
        assert "Активный" in act.list_row(name)

    with step("1 - Zakaz: QA mijoz, TMS-1 (Rozrichnaya) × 5 → Сумма 550"):
        start_order(o, 5)
        assert num(o.row(D.TMS1)["amount"]) == 550, o.row(D.TMS1)

    with step("2 - «Акции»: aksiya, «Получить бонус», «Получить» tumbleri o'chiq"):
        o.tab("Акции")
        expect(main).to_contain_text(name)
        expect(main).to_contain_text("Получить бонус")
        switch = main.get_by_role("switch").first
        expect(switch).to_have_attribute("aria-checked", "false")

    with step("3 - «Получить» yoqiladi → tumbler va radio yoniq, TMS-1 «Значение» 1"):
        switch.click()
        expect(switch).to_have_attribute("aria-checked", "true", timeout=10_000)
        expect(main.locator("input[type=radio]").first).to_have_attribute("aria-checked", "true", timeout=10_000)
        expect(main).to_contain_text(D.TMS1_FULL)

    with step(f"4 - «Наличные деньги», ТТН {ttn_value} → «Сохранить»"):
        o.to_finish()
        o.save(D.PAYMENT_CASH, ttn_value)
        row = o.find_by_ttn(ttn_value)
        allure.attach(str(row), name="zakaz")

    with step("5 - Заказ / Просмотр → «Акция» tabi: TMS-1, aksiya teg, «Количество продажи» 1, Цена 0"):
        o.open_view(row["deal_id"])
        main.get_by_text("Акция", exact=True).last.click()
        page.wait_for_timeout(2_500)
        text = main.inner_text()
        tail = text[text.find("Код ТМЦ"):]
        allure.attach(tail[:1500], name="«Акция» tabi")
        assert D.TMS1_FULL in tail and name in tail, f"«Акция» tabida bonus yo'q:\n{tail[:800]}"
        assert o.view_footer()["Общее количество"] == 1, o.view_footer()

    with step("6 - Tozalash: aksiya «Неактивный»"):
        act.deactivate(name)
