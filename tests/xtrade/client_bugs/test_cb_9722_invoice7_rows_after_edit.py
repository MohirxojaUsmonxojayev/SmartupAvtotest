"""
TC-CB-9722 — Status «Отгружен» → «В обработке» va miqdor tahriridan keyin «Накладная №7» da har SKU bitta qator.

Jira: DEV-9722 (Customer Care, yaratilgan 18.08.2026, CLOSED) — mijozda vaznli TMC miqdori tahrirlangach накладнаяда
qo'shimcha qatorlar chiqqan (4 SKU o'rniga 7).
TC: SmartUp_QA/Regression/Test_caselar/03_Продажа/11_Заказы/test_cases.md (COWORK-018, 16.11 Pass).
Yozuv: zakaz (QA mijoz, TMS litr 3 → 2 + TMS-1 1), ТТН `<cb_prefix>9722-<HHMMSS>`, oxirida «В обработке».
Vaznli (kg) TMC test bazasida yo'q — TC kabi litrli TMS litr.
"""
import allure
from playwright.sync_api import Page
from qase.pytest import qase

from tests.xtrade.client_bugs import data as D
from tests.xtrade.client_bugs._action_flow import start_order, ttn as make_ttn
from tests.xtrade.client_bugs.pages.cb_order import CbOrder, num, print_rows
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Заказы")]


@qase.id(105)  # TC-CB-9722
@title("TC-CB-9722 (DEV-9722): «Накладная №7» — tahrirdan keyin har SKU bitta qator")
def test_cb_9722_invoice7_rows_after_edit(auth, page: Page, server: dict, cb_prefix: str):
    o = CbOrder(page, server["base_url"])
    ttn = make_ttn(cb_prefix, "9722")
    auth.switch_filial(server["default_filial"])
    before = o.top_deal_id()

    with step(f"1 - Zakaz: TMS litr × 3 + TMS-1 × 1, Наличные деньги, ТТН {ttn} → Сумма 410"):
        start_order(o, 1)
        o.add(D.SKLAD, D.PRICE_TYPE, D.TMS_LITR, 3)
        assert o.footer()["ИТОГО"] == 410, o.footer()
        o.to_finish()
        o.save(D.PAYMENT_CASH, ttn)
        row = o.new_order(before, D.CLIENT_A_FULL)
        deal = row["deal_id"]
        allure.attach(str(row), name="zakaz")
        assert row["delivery_number"] == ttn and num(row["total_amount"]) == 410, row

    with step("2 - «Изменить статус» → «Отгружен»"):
        o.set_status(deal, D.CLIENT_A, "Отгружен")

    with step("3 - «Изменить статус» → «В обработке»"):
        o.set_status(deal, D.CLIENT_A, "В обработке")

    with step("4 - «Редактировать» → TMS litr «Кол-во» 3 → 2 → SKU 2, ИТОГО 310 → «Сохранить»"):
        o.open_edit(deal, D.CLIENT_A)
        o.set_qty(D.TMS_LITR, 2)
        f = o.footer()
        assert f["SKU"] == 2 and f["ИТОГО"] == 310, f
        o.to_finish()
        o.save(None, None)
        row = o.list_row(deal, D.CLIENT_A)
        assert num(row["total_amount"]) == 310 and row["status_name"] == "В обработке", row

    with step("5 - «Накладные» → «Накладная №7»: 2 qator (TMS litr 2 / 300→200, TMS-1 1 / 110), Итого 310"):
        rep = o.print_form(deal, D.CLIENT_A, "Накладная №7")
        try:
            text = rep.locator("body").inner_text()
            allure.attach(text, name="Накладная №7")
            rows = print_rows(rep)
        finally:
            rep.close()
        products = [r[1] for r in rows]
        assert products == [D.TMS_LITR, D.TMS1], f"Накладная №7 qatorlari (har SKU bitta bo'lishi kerak): {rows}"
        litr, tms1 = rows
        assert num(litr[4]) == 2 and num(litr[6]) == 200, f"TMS litr qatori: {litr}"
        assert num(tms1[4]) == 1 and num(tms1[6]) == 110, f"TMS-1 qatori: {tms1}"
