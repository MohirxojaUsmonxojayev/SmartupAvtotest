"""
TC-CB-7926 — Arxivdan tiklangan zakazda экспедитор va автотранспорт (водитель) saqlanadi.

Jira: DEV-7926 (Customer Care, yaratilgan 27.03.2026, CLOSED) — mijozda zakaz «Архив» dan tiklangach экспедитор va
водитель zakazdan o'chib ketgan; to'lov turi o'zgarishi ham ta'sir qilgan.
TC: SmartUp_QA/Regression/Test_caselar/03_Продажа/11_Заказы/test_cases.md (COWORK-016, 16.11 Pass).
Ma'lumot: TC — Sotish sum «Цена» 1 000 × 2; avtotest — Rozrichnaya TMS-1 (110) × 2 = 220. Экспедитор «Aliyev Ali»,
«Автотранспорт» BMWxan (mavjud, faqat tanlanadi). xtrade'da alohida «Водитель» maydoni yo'q — «Автотранспорт».
Yozuv: zakaz `<cb_prefix>7926-<HHMMSS>` (oxirida tiklangan, «Доставлен», «Перечисление»).
"""
import allure
from playwright.sync_api import Page
from qase.pytest import qase

from tests.xtrade.client_bugs import data as D
from tests.xtrade.client_bugs._action_flow import start_order, ttn as make_ttn
from tests.xtrade.client_bugs.pages.cb_order import CbOrder, num
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Заказы")]


def _expect_expeditor_van(o: CbOrder, deal: str, where: str):
    o.open_view(deal)
    o.view_tab("Дополнительная информация")
    got = (o.view_field("Экспедитор"), o.view_field("Автотранспорт"))
    allure.attach(str(got), name=f"Экспедитор / Автотранспорт — {where}")
    assert got == (D.EXPEDITOR, D.VAN_NAME), f"{where}: Экспедитор/Автотранспорт {got} ≠ {(D.EXPEDITOR, D.VAN_NAME)}"


@qase.id(124)  # TC-CB-7926
@title("TC-CB-7926 (DEV-7926): arxivdan tiklangan zakazda Экспедитор va Автотранспорт saqlanadi")
def test_cb_7926_restore_keeps_expeditor_van(auth, page: Page, server: dict, cb_prefix: str):
    o = CbOrder(page, server["base_url"])
    ttn = make_ttn(cb_prefix, "7926")
    auth.switch_filial(server["default_filial"])
    before = o.top_deal_id()

    with step(f"1 - Zakaz TMS-1 × 2; 3-qadam: Наличные деньги, Экспедитор, Автотранспорт, ТТН {ttn} → Сумма 220"):
        start_order(o, 2)
        o.to_finish()
        o.so._pick("Экспедитор", D.EXPEDITOR, exact=True)
        o.pick_van(D.VAN)
        o.save(D.PAYMENT_CASH, ttn)
        row = o.new_order(before, D.CLIENT_A_FULL)
        deal = row["deal_id"]
        assert row["delivery_number"] == ttn and num(row["total_amount"]) == 220 and row["status_name"] == "Новый", row

    with step("2 - Заказ / Просмотр → «Дополнительная информация»: Экспедитор, Автотранспорт"):
        _expect_expeditor_van(o, deal, "saqlangandan keyin")

    with step("3 - «Изменить статус» → «Архив» → Архив заказов: Сумма 220, Наличные деньги"):
        o.set_status(deal, D.CLIENT_A, "Архив")
        a = o.archive_row(deal, D.CLIENT_A)
        assert num(a["total_amount"]) == 220 and a["payment_type_name"] == D.PAYMENT_CASH, a

    with step("4 - Архив заказов → «Восстановить» → «Да» → zakaz Заказы ro'yxatida"):
        o.archive_restore(deal, D.CLIENT_A)
        st1 = o.list_row(deal, D.CLIENT_A)["status_name"]
        allure.attach(st1, name="tiklangan status")

    with step("5 - Tiklangan zakaz: Экспедитор va Автотранспорт bo'sh emas (2-qadamdagi qiymatlar)"):
        _expect_expeditor_van(o, deal, "1-tiklashdan keyin")

    with step("6 - Yana «Архив» → «Изменить тип оплаты» = «Перечисление» → Архив qatorida Перечисление"):
        o.set_status(deal, D.CLIENT_A, "Архив")
        o.archive_change_payment(deal, D.CLIENT_A, "Перечисление")
        a = o.archive_row(deal, D.CLIENT_A)
        assert a["payment_type_name"] == "Перечисление", a

    with step("7 - «Восстановить» → Просмотр: Тип оплаты «Перечисление», Экспедитор/Автотранспорт o'zgarmagan"):
        o.archive_restore(deal, D.CLIENT_A)
        o.open_view(deal)
        assert o.view_field("Тип оплаты") == "Перечисление", o.view_field("Тип оплаты")
        _expect_expeditor_van(o, deal, "to'lov turi o'zgarib, 2-tiklashdan keyin")
