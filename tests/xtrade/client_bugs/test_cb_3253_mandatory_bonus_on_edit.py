"""
TC-CB-3253 — Aksiyadan oldin (shartga yetmagan) yaratilgan zakaz «Редактировать» da miqdor shartga yetkazilsa
majburiy bonus aksiya avtomatik qo'llanadi.

Jira: DEV-3253 (Customer Care, yaratilgan 28.08.2024, CLOSED) — mijozda majburiy aksiya (5 ta → 1 bonus) ba'zan
avtomatik ishlamagan, zakazni tahrirlab qo'lda yoqish kerak bo'lgan.
TC: SmartUp_QA/Regression/Test_caselar/03_Продажа/11_Заказы/test_cases.md (COWORK-032, 17.11 Pass).
Avtotestda: TC-CB-3447 aksiyasi (o'z nusxasi) yaratiladi; «aksiyasiz» zakaz — TMS-1 × 1 (shart 5 dan past,
«Акции» bo'sh), keyin tahrirda 10.
Yozuvlar: aksiya `<cb_prefix><DDMM>-3253-<HHMMSS>` (oxirida «Неактивный»), zakaz ТТН `<cb_prefix>3253-<HHMMSS>`.
"""
import allure
from playwright.sync_api import Page
from qase.pytest import qase

from tests.xtrade.client_bugs import data as D
from tests.xtrade.client_bugs._action_flow import (action_name, create_tms1_bonus_action, open_edit_by_ttn,
                                                    promo_text, start_order, ttn)
from tests.xtrade.client_bugs.pages.cb_action import CbAction
from tests.xtrade.client_bugs.pages.cb_order import CbOrder, num
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Акции")]


@qase.id(121)  # TC-CB-3253
@title("TC-CB-3253 (DEV-3253): tahrirda miqdor 1 → 10 — majburiy bonus avtomatik")
def test_cb_3253_mandatory_bonus_on_edit(auth, page: Page, server: dict, cb_prefix: str, cb_action_cleanup: list):
    act, o = CbAction(page, server["base_url"]), CbOrder(page, server["base_url"])
    name, ttn_value = action_name(cb_prefix, "3253"), ttn(cb_prefix, "3253")
    auth.switch_filial(server["default_filial"])

    with step(f"1 - Aksiya «{name}» (Обязательная Да, TMS-1 ≥ 5 → TMS-1 × 1) «Активный»"):
        create_tms1_bonus_action(act, name, mandatory=True, cleanup=cb_action_cleanup)
        assert "Активный" in act.list_row(name)

    with step(f"2 - Zakaz TMS-1 × 1 (shartga yetmaydi): «Акции» bo'sh → saqlash (ТТН {ttn_value})"):
        start_order(o, 1)
        text = promo_text(o)
        assert name not in text and "Бонус получен" not in text, "TMS-1 × 1 da aksiya qo'llandi (shart 5)"
        o.to_finish()
        o.save(D.PAYMENT_CASH, ttn_value)

    with step("3 - «Редактировать» → «Далее»: TMS-1 «Кол-во» 1, «Акции» bo'sh"):
        open_edit_by_ttn(o, ttn_value)
        assert o.row(D.TMS1)["quantity"] == "1", o.row(D.TMS1)
        assert name not in promo_text(o)
        o.tab("Товар")

    with step("4 - «Кол-во» = 10 → «Акции»: aksiya, «Бонус обязателен», «Бонус получен», TMS-1 — qo'lda yoqmasdan"):
        o.set_qty(D.TMS1, 10)
        text = promo_text(o)
        assert name in text and "Бонус обязателен" in text, f"tahrirda aksiya chiqmadi:\n{text[-800:]}"
        assert "Бонус получен" in text, "tahrirda majburiy bonus avtomatik qo'llanmadi («Бонус получен» yo'q)"
        assert D.TMS1_FULL in text

    with step("5 - «Далее» → «Сохранить» → Заказ / Просмотр: Общее количество 10, Сумма 1 100"):
        o.to_finish()
        o.save(None, None)
        row = o.find_by_ttn(ttn_value)
        o.open_view(row["deal_id"])
        v = o.view_footer()
        allure.attach(str(v), name="ko'rish")
        assert v["Общее количество"] == 10 and v["Сумма"] == 1100, v

    with step("6 - Tozalash: aksiya «Неактивный»"):
        act.deactivate(name)
