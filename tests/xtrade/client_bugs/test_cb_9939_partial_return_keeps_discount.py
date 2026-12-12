"""
TC-CB-9939 — Chegirmali zakazdan qisman vozvrat: chegirma bekor bo'lmaydi, qolgan miqdorga proporsional qoladi.

Jira: DEV-9939 (Customer Care, yaratilgan 08.09.2026, CLOSED) — mijozda qisman vozvratda chegirma butunlay bekor qilingan.
TC: SmartUp_QA/Regression/Test_caselar/03_Продажа/11_Заказы/test_cases.md (COWORK-016, 16.11 Pass).
Ma'lumot TC'dagidan farqli (mantiq bir xil): TC — TMS-1 «Цена» qo'lda 1 000 × 10; avtotest — QA zona narx turi
Rozrichnaya (TMS-1 = 110) × 10, «-10 %» → 990; 4 dona qaytarilgach 6 × 110 − 10 % = 594, chegirma -66.
Yozuv: zakaz `<cb_prefix>9939-<HHMMSS>` (Доставлен) + отказ 4 dona («Обмен»).
"""
import allure
from playwright.sync_api import Page
from qase.pytest import qase

from tests.xtrade.client_bugs import data as D
from tests.xtrade.client_bugs._action_flow import start_order, ttn as make_ttn
from tests.xtrade.client_bugs.pages.cb_order import _ROW_JS, CbOrder, num
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Заказы")]


def _return_row(o: CbOrder) -> dict:
    return o.page.locator("main .smt-data-row").filter(has_text=D.TMS1).first.evaluate(_ROW_JS)


@qase.id(125)  # TC-CB-9939
@title("TC-CB-9939 (DEV-9939): qisman vozvratda chegirma proporsional qoladi")
def test_cb_9939_partial_return_keeps_discount(auth, page: Page, server: dict, cb_prefix: str):
    o = CbOrder(page, server["base_url"])
    ttn = make_ttn(cb_prefix, "9939")
    auth.switch_filial(server["default_filial"])
    before = o.top_deal_id()

    with step("1 - Zakaz: TMS-1 × 10, «Скидка/наценка» -10 % → Сумма 1 100, скидка -110, ИТОГО 990"):
        start_order(o, 10)
        o.set_margin_percent(D.TMS1, "-10")
        r = o.row(D.TMS1)
        assert num(r["amount"]) == 1100 and num(r["margin_amount"]) == -110 and num(r["sold_amount"]) == 990, r
        assert o.footer()["ИТОГО"] == 990, o.footer()

    with step(f"2 - «Сохранить» (ТТН {ttn}) → ro'yxatda Сумма 990, «Новый»"):
        o.to_finish()
        o.save(D.PAYMENT_CASH, ttn)
        row = o.new_order(before, D.CLIENT_A_FULL)
        deal = row["deal_id"]
        assert row["delivery_number"] == ttn and num(row["total_amount"]) == 990 and row["status_name"] == "Новый", row

    with step("3 - «Изменить статус» → «Доставлен»"):
        o.set_status(deal, D.CLIENT_A, "Доставлен")

    with step("4 - «Отказ» (Возврат): Сумма заказа 990; qator Кол-во 10, Возврат 0, -10 %, 1 100 / -110"):
        o.so.open_return(deal)
        assert num(o.so._order_sum()) == 990, o.so._order_sum()
        r = _return_row(o)
        allure.attach(str(r), name="vozvrat qatori (oldin)")
        assert num(r["quantity"]) == 10 and num(r["return"]) == 0 and r["margin_value"].startswith("-10"), r
        assert num(r["amount"]) == 1100 and num(r["margin_amount"]) == -110, r

    with step("5 - «Возврат» = 4 → Сумма заказа 594; qator Сумма 660, скидка -66, ИТОГО 594 (chegirma saqlanadi)"):
        inp = o.page.locator("main .smt-data-row").filter(has_text=D.TMS1).first.locator(
            "[data-smt-col-key=return] input").first
        inp.click(); inp.press("ControlOrMeta+A"); inp.press("Backspace"); inp.fill("4"); inp.press("Tab")
        o.page.wait_for_timeout(2_000)
        r = _return_row(o)
        allure.attach(str(r), name="vozvrat qatori (4 dona)")
        assert num(r["margin_amount"]) == -66, f"chegirma proporsional emas (bekor bo'lgan?): {r}"
        assert num(r["amount"]) == 660 and num(r["total_amount"]) == 594, r
        assert num(o.so._order_sum()) == 594, o.so._order_sum()

    with step("6 - «Причина возврата» = «Обмен» → «Сохранить» → «Да» → xato yo'q"):
        o.so._pick("Причина возврата", "Обмен", exact=True)
        o.b.save()
        o.b.confirm_yes_if_any(timeout=10_000)
        o.page.wait_for_timeout(2_500)
        errs = [t for t in o.page.locator("[role=dialog]:visible").all_inner_texts() if "Ошибка" in t]
        assert not errs, f"vozvrat saqlanmadi: {errs}"

    with step("7 - Ro'yxatda zakaz: Сумма 594, «Доставлен»; qayta ochilgan отказ formasida ham 594"):
        row = o.list_row(deal, D.CLIENT_A)
        assert num(row["total_amount"]) == 594 and row["status_name"] == "Доставлен", row
        o.so.expect_return_persisted(deal, 594)
