"""
TC-CB-3447 — «Обязательная» = «Да» bonus aksiya (5 ta TMC → 1 bonus) zakaz yaratishda va tahrirlashda avtomatik
qo'llanadi.

Jira: DEV-3447 (Customer Care, yaratilgan 25.09.2024, CLOSED) — mijozda majburiy aksiya ba'zan avtomatik ishlamagan,
zakazni tahrirlab qo'lda yoqish kerak bo'lgan.
TC: SmartUp_QA/Regression/Test_caselar/03_Продажа/11_Заказы/test_cases.md (COWORK-031, 17.11 Pass).
Yozuvlar: aksiya `<cb_prefix><DDMM>-3447-<HHMMSS>` (test oxirida «Неактивный», `cb_action_cleanup`), zakaz
ТТН `<cb_prefix>3447-<HHMMSS>` («Новый»).
DIQQAT: aksiya faol turgan ~2 daqiqada TMS-1 ≥ 5 bo'lgan boshqa zakazlarga ham bonus tushadi (Room - Yashnobod).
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


def _assert_bonus(text: str, action: str, where: str):
    assert action in text, f"{where}: «Акции» tabida aksiya «{action}» yo'q:\n{text[-800:]}"
    assert "Бонус обязателен" in text, f"{where}: «Бонус обязателен» yo'q"
    assert "Бонус получен" in text, f"{where}: «Бонус получен» yo'q — bonus avtomatik qo'llanmadi"
    assert D.TMS1_FULL in text, f"{where}: bonus TMC {D.TMS1_FULL} yo'q"


@qase.id(115)  # TC-CB-3447
@title("TC-CB-3447 (DEV-3447): majburiy bonus aksiya yaratishda va tahrirda avtomatik")
def test_cb_3447_mandatory_bonus_action(auth, page: Page, server: dict, cb_prefix: str, cb_action_cleanup: list):
    act, o = CbAction(page, server["base_url"]), CbOrder(page, server["base_url"])
    name, ttn_value = action_name(cb_prefix, "3447"), ttn(cb_prefix, "3447")
    auth.switch_filial(server["default_filial"])

    with step(f"1 - Aksiya «{name}»: Обязательная Да, TMS-1 ≥ 5 → TMS-1 × 1 → ro'yxatda «Активный»"):
        create_tms1_bonus_action(act, name, mandatory=True, cleanup=cb_action_cleanup)
        assert "Активный" in act.list_row(name)

    with step("2 - Zakaz: QA mijoz, TMS-1 (Rozrichnaya) × 5 → Сумма 550"):
        start_order(o, 5)
        assert num(o.row(D.TMS1)["amount"]) == 550, o.row(D.TMS1)

    with step("3 - «Акции» tabi: «1», «Бонус обязателен», «Бонус получен», TMS-1 — qo'lda yoqmasdan"):
        text = promo_text(o)
        assert "Акции\n1" in text, "«Акции» tab nomida «1» yo'q"
        _assert_bonus(text, name, "yaratish")

    with step(f"4 - «Наличные деньги», ТТН {ttn_value} → «Сохранить» → ro'yxatda Сумма 550, «Новый»"):
        o.to_finish()
        o.save(D.PAYMENT_CASH, ttn_value)
        row = o.find_by_ttn(ttn_value)
        allure.attach(str(row), name="zakaz")
        assert num(row["total_amount"]) == 550 and row["status_name"] == "Новый", row

    with step("5 - «Редактировать» → «Далее» → «Акции»: bonus saqlangan"):
        open_edit_by_ttn(o, ttn_value)
        _assert_bonus(promo_text(o), name, "tahrir")
        o.close_without_save()

    with step("6 - Tozalash: aksiya «Неактивный»"):
        act.deactivate(name)
