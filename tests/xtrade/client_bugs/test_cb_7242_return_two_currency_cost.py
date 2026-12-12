"""
TC-CB-7242 — Ikki valyutali hisobda (sotuv — so'm, qoldiq — USD) sotuvdan vozvrat summasi to'g'ri qayta hisoblanadi.

Jira: DEV-7242 (Customer Care, yaratilgan 11.02.2026, CLOSED) — mijozda vozvrat summasi qayta hisoblanmay dollar
sifatida olingan.
TC: SmartUp_QA/Regression/Test_caselar/03_Продажа/14_Возвраты/test_cases.md (COWORK-030, 16–17.11 Pass).
Tannarx (T) qat'iy yozilmaydi — zakaz «Проводки» dagi Кт 2910 summasidan olinadi (16.11: 6 000, 24.11: 8 000 so'm).
Yozuvlar: zakaz TMS-1 × 1 (Sotish sum 10 000) ТТН `<cb_prefix>7242-<HHMMSS>` (Архив); vozvrat «Архив».
"""
import allure
from playwright.sync_api import Page
from qase.pytest import qase

from tests.xtrade.client_bugs import data as D
from tests.xtrade.client_bugs._action_flow import ttn as make_ttn
from tests.xtrade.client_bugs._return_flow import archived_order, stock_in, stock_out
from tests.xtrade.client_bugs.pages.cb_order import CbOrder, num
from tests.xtrade.client_bugs.pages.cb_return import CbReturn
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Возвраты")]


@qase.id(127)  # TC-CB-7242
@title("TC-CB-7242 (DEV-7242): so'm sotuv / USD qoldiq — vozvrat so'mda, kirim asl tannarxda")
def test_cb_7242_return_two_currency_cost(auth, page: Page, server: dict, cb_prefix: str):
    o, rt = CbOrder(page, server["base_url"]), CbReturn(page, server["base_url"])
    ttn = make_ttn(cb_prefix, "7242")
    auth.switch_filial(server["default_filial"])

    with step(f"1-2 - Zakaz TMS-1 × 1 (Sotish sum), Наличные деньги, ТТН {ttn} → «Доставлен» → «Архив»"):
        arch = archived_order(o, ttn, qty=1)
        deal = arch["deal_id"]
        assert arch["currency_name"] == "Узбекский сум" and num(arch["total_amount"]) == D.TMS1_PRICE_SUM, arch

    with step("3 - Архив заказов → «Проводки»: sotuv Дт 4010 / Кт 9020; ombor Дт 9120 / Кт 2910 = T"):
        sale = o.archive_transactions(deal, D.CLIENT_A)
        allure.attach("\n".join(map(str, sale)), name="zakaz проводки")
        assert any(e["debit"] == "4010" and e["credit"] == "9020" for e in sale), f"Дт 4010 / Кт 9020 yo'q: {sale}"
        out = stock_out(sale)
        cost = out["amount"]
        assert out["qty"] == 1 and cost > 0, out

    with step("4 - Возвраты → «Создать»: Валюта сум, «Валюта для учета остатков» Доллар США, Курс; ТМЦ: "
              "Цена возврата = T, Цены продажи 10 000, Скидка/наценка = 10 000 − T, Сумма к оплате 10 000"):
        rt.open_create()
        rt.main_info(deal, D.SKLAD)
        cur = (rt.value("Валюта"), rt.value("Валюта для учета остатков"))
        allure.attach(f"{cur}, курс {rt.b.control('Валюта для учета остатков').locator('xpath=following::input[1]').input_value()}",
                      name="valyutalar")
        assert cur == ("Узбекский сум", "Доллар США"), cur
        rt.next()
        r = rt.row(D.TMS1)
        allure.attach(str(r), name="ТМЦ qatori")
        assert num(r["quantity"]) == 1, r
        assert abs(num(r["price"]) - cost) < 0.01, f"«Цена возврата» {r['price']} ≠ tannarx {cost}"
        assert num(r["choose_price"]) == D.TMS1_PRICE_SUM, r
        assert abs(num(r["margin"]) - (D.TMS1_PRICE_SUM - cost)) < 0.01, f"«Скидка/наценка» ≠ 10 000 − T: {r}"
        assert num(r["amount_with_margin"]) == D.TMS1_PRICE_SUM, r

    with step("5 - «Далее» → Примечание → «Далее» → «Статус» Архив → «Сохранить» → ro'yxatda «Архив», 10 000"):
        rt.next()
        rt.extra_info(payment=D.PAYMENT_CASH, reason="Обмен", note=f"{ttn}-R")
        rt.next()
        rt.save("Архив")
        row = rt.list_row()
        assert row["status_name"] == "Архив" and num(row["total_amount"]) == D.TMS1_PRICE_SUM, row

    with step("6 - Vozvrat «Проводки»: kirim Дт 2910 = T (sotuvdagi Кт 2910); mijozga 10 000 so'm (Кт 6310)"):
        ret = rt.transactions()
        allure.attach("\n".join(map(str, ret)), name="vozvrat проводки")
        inc = stock_in(ret)
        assert inc["qty"] == 1 and abs(inc["amount"] - cost) < 0.01, \
            f"vozvrat kirimi {inc['amount']} ≠ sotuvdagi tannarx {cost} (dollar summasi so'm sifatida olinganmi?)"
        client = sum(e["amount"] for e in ret if e["credit"] == "6310")
        assert abs(client - D.TMS1_PRICE_SUM) < 0.01, f"mijozga qaytariladigan summa (Кт 6310) {client} ≠ 10 000"
