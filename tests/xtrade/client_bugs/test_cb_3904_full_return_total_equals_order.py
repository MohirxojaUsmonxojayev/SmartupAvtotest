"""
TC-CB-3904 — «Архив заказов» dagi zakaz ИД bo'yicha to'liq vozvratning ИТОГО summasi zakaz summasiga teng.

Jira: DEV-3904 (Customer Care, yaratilgan 29.11.2024, CLOSED) — arxiv orqali vozvratda yakuniy summa noto'g'ri.
TC: SmartUp_QA/Regression/Test_caselar/03_Продажа/14_Возвраты/test_cases.md (COWORK-027, 16.11 Pass).
Kutilgan natija «chegirma/НДС hisobga olingan» — shu sabab avtotest zakazi chegirmali: TMS-1 × 2 (Sotish sum 10 000),
«-10 %» → 18 000. Yozuvlar: zakaz ТТН `<cb_prefix>3904-<HHMMSS>` (Архив), vozvrat (Примечание ТТН + «-R», «Архив»).
"""
import allure
from playwright.sync_api import Page
from qase.pytest import qase

from tests.xtrade.client_bugs import data as D
from tests.xtrade.client_bugs._action_flow import ttn as make_ttn
from tests.xtrade.client_bugs._return_flow import archived_order
from tests.xtrade.client_bugs.pages.cb_order import CbOrder, num
from tests.xtrade.client_bugs.pages.cb_return import CbReturn
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Возвраты")]

ORDER_SUM = 18_000   # 2 × 10 000 − 10 %


@qase.id(133)  # TC-CB-3904
@title("TC-CB-3904 (DEV-3904): arxiv zakaz bo'yicha to'liq vozvrat ИТОГО = zakaz summasi")
def test_cb_3904_full_return_total_equals_order(auth, page: Page, server: dict, cb_prefix: str):
    o, rt = CbOrder(page, server["base_url"]), CbReturn(page, server["base_url"])
    ttn = make_ttn(cb_prefix, "3904")
    auth.switch_filial(server["default_filial"])

    with step(f"0 - Old shart: QA zakaz TMS-1 × 2, -10 % → {ORDER_SUM}, ТТН {ttn} → Доставлен → Архив"):
        arch = archived_order(o, ttn, qty=2, margin_percent="-10")
        deal = arch["deal_id"]
        assert num(arch["total_amount"]) == ORDER_SUM, arch

    with step("1 - «ИД заказа» = arxiv zakaz → barcha TMC to'liq (Кол-во возврата = Кол-во заказа) → «Сохранить» (Архив)"):
        rt.open_create()
        rt.main_info(deal, D.SKLAD)
        rt.next()
        r = rt.row(D.TMS1)
        allure.attach(str(r), name="ТМЦ qatori")
        assert num(r["quantity"]) == num(r["order_quantity"]) == 2, r
        assert num(r["amount_with_margin"]) == ORDER_SUM, f"«Сумма к оплате» ≠ zakaz summasi: {r}"
        rt.next()
        rt.extra_info(payment=D.PAYMENT_CASH, reason="Обмен", note=f"{ttn}-R")
        rt.next()
        total = rt.finish_amount("Итоговая сумма возврата с учетом общей скидки/наценки к заказу")
        assert total == ORDER_SUM, f"«Итоговая сумма возврата» {total} ≠ zakaz {ORDER_SUM}"
        rt.save()

    with step(f"2 - «Возвраты» ro'yxatida ИТОГО = {ORDER_SUM} (zakaz summasi)"):
        row = rt.list_row()
        allure.attach(str(row), name="vozvrat")
        assert num(row["total_amount"]) == ORDER_SUM, f"vozvrat ИТОГО {row['total_amount']} ≠ zakaz {ORDER_SUM}"

    with step("3 - Vozvrat «Архив» ga → summa o'zgarmaydi"):
        rt.set_status("Архив")
        row = rt.list_row()
        assert row["status_name"] == "Архив" and num(row["total_amount"]) == ORDER_SUM, row
