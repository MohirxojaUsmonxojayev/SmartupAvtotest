"""
TC-CB-6986 — Zakaz bo'yicha vozvrat «Сумма и сумма в базовой валюте должны быть равны…» xatosisiz saqlanadi va
«Архив» ga o'tadi.

Jira: DEV-6986 (Customer Care, yaratilgan 08.01.2026, CLOSED) — mijozda zakaz bo'yicha vozvrat «Сумма = 18, сумма в
базовой валюте = 223200» xatosi bilan saqlanmagan.
TC: SmartUp_QA/Regression/Test_caselar/03_Продажа/14_Возвраты/test_cases.md (COWORK-024, 16.11 Pass).
Old shart (avtotest o'zi yaratadi): so'mdagi arxivlangan QA zakaz (TMS-1 × 1, Sotish sum 10 000).
Yozuvlar: zakaz ТТН `<cb_prefix>6986-<HHMMSS>` (Архив), vozvrat (Примечание shu ТТН + «-R»; oxirida «Архив»).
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


@qase.id(128)  # TC-CB-6986
@title("TC-CB-6986 (DEV-6986): zakaz bo'yicha vozvrat bazaviy valyuta xatosisiz saqlanadi va arxivlanadi")
def test_cb_6986_return_saves_without_base_currency_error(auth, page: Page, server: dict, cb_prefix: str):
    o, rt = CbOrder(page, server["base_url"]), CbReturn(page, server["base_url"])
    ttn = make_ttn(cb_prefix, "6986")
    auth.switch_filial(server["default_filial"])

    with step(f"0 - Old shart: so'mdagi QA zakaz TMS-1 × 1 (10 000), ТТН {ttn} → Доставлен → Архив"):
        deal = archived_order(o, ttn, qty=1)["deal_id"]

    with step("1 - Возвраты → «Создать» → «ИД заказа», «Склад» → «Далее» ×3 → «Сумма возврата» 10 000, «Черновик»"):
        rt.open_create()
        rt.main_info(deal, D.SKLAD)
        assert rt.value("Валюта") == "Узбекский сум", rt.value("Валюта")
        rt.next()
        r = rt.row(D.TMS1)
        assert num(r["quantity"]) == 1 and num(r["amount_with_margin"]) == D.TMS1_PRICE_SUM, r
        rt.next()
        rt.extra_info(payment=D.PAYMENT_CASH, reason="Обмен", note=f"{ttn}-R")
        rt.next()
        assert rt.finish_amount("Сумма возврата") == D.TMS1_PRICE_SUM
        assert rt.b.select_value("Статус").startswith("Черновик"), rt.b.select_value("Статус")

    with step("2 - «Сохранить» → «Да» → xatosiz (bazaviy valyuta xatosi yo'q); ro'yxatda Черновик, 10 000"):
        rt.save()
        row = rt.list_row()
        allure.attach(str(row), name="vozvrat")
        assert row["status_name"] == "Черновик" and num(row["total_amount"]) == D.TMS1_PRICE_SUM, row

    with step("3 - Ro'yxatda «Статус» → «Архив» → «Да» → «Архив»"):
        rt.set_status("Архив")
        row = rt.list_row()
        assert row["status_name"] == "Архив", row
