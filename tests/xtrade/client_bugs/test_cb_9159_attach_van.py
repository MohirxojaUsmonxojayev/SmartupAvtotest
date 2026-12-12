"""
TC-CB-9159 — «Заказ (прикрепление)» formasida «Автотранспорт» tanlash xatosiz ishlaydi va saqlanadi.

Jira: DEV-9159 (Customer Care, yaratilgan 10.07.2026, CLOSED) — mijozda «Автотранспорт» tanlanganda «exact fetch returns
more than requested number of rows» xatosi chiqqan (bir xil davlat raqamli mashinalar).
TC: SmartUp_QA/Regression/Test_caselar/03_Продажа/11_Заказы/test_cases.md (COWORK-024, 16.11 Pass).
Old shart: ro'yxatda bir xil raqamli ≥ 2 mashina (24.11: BMWxan / QA-VAN-1e / qa-van-dup — 10B888BB) — yo'q bo'lsa
muhit xatosi. Yozuv: zakaz `<cb_prefix>9159-<HHMMSS>` («Новый», Автотранспорт BMWxan).
"""
import allure
from playwright.sync_api import Page
from qase.pytest import qase

from tests.xtrade.client_bugs import data as D
from tests.xtrade.client_bugs._action_flow import start_order, ttn as make_ttn
from tests.xtrade.client_bugs.pages.cb_order import CbOrder
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Заказы")]


@qase.id(114)  # TC-CB-9159
@title("TC-CB-9159 (DEV-9159): «Заказ (прикрепление)» — Автотранспорт xatosiz tanlanadi va saqlanadi")
def test_cb_9159_attach_van(auth, page: Page, server: dict, cb_prefix: str):
    o = CbOrder(page, server["base_url"])
    ttn = make_ttn(cb_prefix, "9159")
    auth.switch_filial(server["default_filial"])
    before = o.top_deal_id()

    with step(f"0 - QA zakaz (TMS-1 × 1, ТТН {ttn}, «Новый»)"):
        start_order(o, 1)
        o.to_finish()
        o.save(D.PAYMENT_CASH, ttn)
        deal = o.new_order(before, D.CLIENT_A_FULL)["deal_id"]

    with step("1 - Ro'yxatda zakazni belgilash → «Прикрепить к заказам (1)» → «Заказ (прикрепление)»"):
        o.open_attach(deal, D.CLIENT_A)

    with step("2 - «Автотранспорт» ✓ → ro'yxat xatosiz ochiladi; bir xil raqamli ≥ 2 mashina (old shart)"):
        o.b.checkbox("Автотранспорт", True)
        sel = page.locator("main smt-data-select[smtkeyfield=van_id]").first
        sel.click()
        page.wait_for_timeout(1_500)
        opts = [t.strip() for t in page.locator(".cdk-overlay-pane").last.locator("li").all_inner_texts()]
        allure.attach("\n".join(opts), name="Автотранспорт variantlari")
        errs = [t for t in page.locator("[role=dialog]:visible").all_inner_texts() if "Ошибка" in t or "exact fetch" in t]
        assert not errs, f"«Автотранспорт» ro'yxatida xato: {errs}"
        plate = D.VAN.split("|")[1]
        if sum(t.endswith(f"|{plate}") for t in opts) < 2:
            raise RuntimeError(f"Old shart: «{plate}» raqamli ≥ 2 mashina yo'q (muhit): {opts}")
        page.keyboard.press("Escape")
        page.wait_for_timeout(500)

    with step(f"3 - «{D.VAN}» → «Сохранить» → xatosiz, ro'yxatga qaytadi"):
        o.pick_van(D.VAN)
        o.b.save()
        o.b.confirm_yes_if_any(timeout=5_000)
        page.wait_for_timeout(2_500)
        errs = [t for t in page.locator("[role=dialog]:visible").all_inner_texts() if "Ошибка" in t or "exact fetch" in t]
        assert not errs, f"«Заказ (прикрепление)» saqlanmadi: {errs}"
        assert "order_attach_data" not in page.url, f"forma yopilmadi: {page.url}"

    with step("4 - Заказ / Просмотр → «Дополнительная информация»: Автотранспорт = BMWxan"):
        o.open_view(deal)
        o.view_tab("Дополнительная информация")
        assert o.view_field("Автотранспорт") == D.VAN_NAME, o.view_field("Автотранспорт")
