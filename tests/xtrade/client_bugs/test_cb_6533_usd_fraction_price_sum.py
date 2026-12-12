"""
TC-CB-6533 — USD narx turidagi kasr narxli TMC (TMS-2 1.5 USD × 50) zakaz summasi aniq 75; «Цена» saqlangandan
keyin ham prays qiymatida (1.5) qoladi.

Jira: DEV-6533 (Customer Care, yaratilgan 20.11.2025, CLOSED) — mijozda 1.1 USD × 50 = 55.1 chiqqan (oraliq yaxlitlash).
TC: SmartUp_QA/Regression/Test_caselar/03_Продажа/11_Заказы/test_cases.md (COWORK-031, 17.11 Pass qisman — zakaz 800789).
Ma'lumot TC bilan bir xil: TMS-2 (код 2003) «Sotish dollar» = 1.5 USD, WH-Yashnobod. USD yaxlitlash sozlamasi
o'zgartirilmaydi (umumiy sozlama) — TC ham uni tekshirmagan.
Yozuv: zakaz ТТН `<cb_prefix>6533-<HHMMSS>` (Новый, 75 USD).
"""
import allure
from playwright.sync_api import Page, expect
from qase.pytest import qase

from config.shards import active_profile
from tests.xtrade.client_bugs import data as D
from tests.xtrade.client_bugs._action_flow import ttn as make_ttn
from tests.xtrade.client_bugs.pages.cb_order import _ROW_JS, CbOrder, num, require_option
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Заказы")]

QTY = 50
PRICE = 1.5
TOTAL = 75


@qase.id(118)  # TC-CB-6533
@title("TC-CB-6533 (DEV-6533): TMS-2 1.5 USD × 50 = 75, «Цена» saqlangandan keyin 1.5")
def test_cb_6533_usd_fraction_price_sum(auth, page: Page, server: dict, cb_prefix: str):
    o = CbOrder(page, server["base_url"])
    ttn = make_ttn(cb_prefix, "6533")
    auth.switch_filial(server["default_filial"])
    before = o.top_deal_id()

    with step("1-2 - Zakaz: Room - Yashnobod, QA mijoz → «Подбор» (WH-Yashnobod, Sotish dollar) TMS-2 × 50"):
        o.open_create()
        require_option(o.b, "Рабочая зона", D.ZONA, active_profile())
        o.step1(D.ZONA, D.SHTAT, D.CLIENT_A)
        o.add(D.SKLAD, D.PRICE_TYPE_USD, D.TMS2, QTY)
        r = o.row(D.TMS2)
        allure.attach(str(r), name="2-qadam qatori")
        assert num(r["price"]) == PRICE, f"«Цена»: {r}"
        assert num(r["quantity"]) == QTY, r
        assert r["amount"].replace(" ", "").replace(" ", "") in ("75", "75.00"), f"«Сумма» 75 emas: {r}"
        assert o.footer()["ИТОГО"] == TOTAL, o.footer()

    with step(f"3 - «Наличные деньги», ТТН {ttn} → «Сохранить»: ro'yxatda Сумма 75"):
        o.to_finish()
        o.b._open_select("Тип оплаты")
        page.wait_for_timeout(1_500)
        pane = page.locator(".cdk-overlay-pane").last
        opts = [t.strip() for t in pane.locator("li, [role=option]").all_inner_texts() if t.strip()]
        print("[cb6533] Тип оплаты:", opts)
        cash = [x for x in opts if x.startswith("Наличн")]
        assert cash, f"«Тип оплаты» da naqd variant yo'q: {opts}"
        pane.get_by_text(cash[0], exact=True).first.click()
        page.wait_for_timeout(1_500)
        o.save(None, ttn)
        row = o.new_order(before, D.CLIENT_A_FULL)
        allure.attach(str(row), name="ro'yxat qatori")
        assert row["delivery_number"] == ttn, row
        assert num(row["total_amount"]) == TOTAL, f"ro'yxatda Сумма: {row}"
        cur = " ".join(v for k, v in row.items() if "currency" in k)
        assert not cur or "Доллар" in cur or "USD" in cur, f"Валюта: {row}"

    with step("4 - Заказ / Просмотр → «Товар»: TMS-2 50 × 1.5 = 75, Итого 75"):
        o.open_view(row["deal_id"])
        main = page.locator("main")
        item = main.locator(".smt-data-row").filter(has_text=D.TMS2).first
        expect(item).to_be_visible(timeout=30_000)
        v = item.evaluate(_ROW_JS)
        allure.attach(str(v), name="Просмотр qatori")
        assert num(v["quantity"]) == QTY, v
        assert num(v["price"]) == PRICE, f"«Цена» 1.5 emas (saqlangandan keyin o'zgargan?): {v}"
        assert num(v["price_without_vat"]) == 1.339286, f"«Цена без НДС»: {v}"
        assert num(v["product_amount"]) == TOTAL and num(v["sold_amount"]) == TOTAL, f"«Сумма» / «Итого» 75 emas: {v}"
        assert o.view_footer()["Итого"] == TOTAL, o.view_footer()
