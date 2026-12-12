"""
TC-CB-10124 — Avtomatik ТТН raqami har yangi zakazga ketma-ket va takrorlanmasdan beriladi.

Jira: DEV-10124 (Customer Care, yaratilgan 30.09.2026, CLOSED) — mijozda avtomatik ТТН raqami ilgari boshqa zakazga
berilgan raqamni qayta olgan (10526 ikki zakazda).
TC: SmartUp_QA/Regression/Test_caselar/03_Продажа/11_Заказы/test_cases.md (COWORK-018, 16.11 Pass).
Old shart (sozlama, faqat o'qiladi — test o'zgartirmaydi): «Генерация номера накладной» yoqilgan, raqam «Новый» da,
«Типы оплаты для автонумерации» = Наличные деньги. Yozuvlar: 2 ta zakaz (QA mijoz, TMS-1 × 1, ТТН bo'sh, «Новый»).
"""
import allure
from playwright.sync_api import Page
from qase.pytest import qase

from tests.xtrade.client_bugs import data as D
from tests.xtrade.client_bugs._action_flow import start_order
from tests.xtrade.client_bugs.pages.cb_order import CbOrder
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Заказы")]


def _numeric_ttns(o: CbOrder) -> list[int]:
    """«Заказы» ro'yxatining 1-sahifasidagi raqamli ТТН'lar."""
    o.b.open_list_page(o.base_url + o.so.LIST_PATH)
    o.page.locator("main smt-data-table .smt-data-row").first.wait_for(timeout=30_000)
    o.page.wait_for_timeout(1_500)
    return [int(t.strip()) for t in o.page.locator("main [data-smt-col-key=delivery_number]").all_text_contents()
            if t.strip().isdigit()]


def _order_without_ttn(o: CbOrder, before: int) -> dict:
    start_order(o, 1)
    o.to_finish()
    o.save(D.PAYMENT_CASH, None)   # ТТН bo'sh — server avtomatik beradi
    return o.new_order(before, D.CLIENT_A_FULL)


@qase.id(104)  # TC-CB-10124
@title("TC-CB-10124 (DEV-10124): avtomatik ТТН — ketma-ket, takrorsiz")
def test_cb_10124_ttn_autonumber(auth, page: Page, server: dict):
    o = CbOrder(page, server["base_url"])
    auth.switch_filial(server["default_filial"])
    before = o.top_deal_id()
    old = _numeric_ttns(o)
    allure.attach(str(old), name="ro'yxatdagi raqamli ТТН (oldin)")

    with step("1-2 - Zakaz 1: ТТН bo'sh, «Наличные деньги» → ro'yxatda raqamli ТТН, avvalgilarning eng kattasidan katta"):
        r1 = _order_without_ttn(o, before)
        allure.attach(str(r1), name="zakaz 1")
        assert r1["delivery_number"].isdigit(), f"zakaz 1 ga avtomatik ТТН berilmadi: {r1}"
        n1 = int(r1["delivery_number"])
        if old:
            assert n1 > max(old), f"ТТН {n1} avvalgi eng katta raqamdan ({max(old)}) katta emas"

    with step("3 - Zakaz 2 xuddi shunday → ТТН = zakaz 1 + 1"):
        r2 = _order_without_ttn(o, int(r1["deal_id"]))
        allure.attach(str(r2), name="zakaz 2")
        assert r2["delivery_number"].isdigit(), f"zakaz 2 ga avtomatik ТТН berilmadi: {r2}"
        assert int(r2["delivery_number"]) == n1 + 1, f"ТТН ketma-ket emas: {n1} → {r2['delivery_number']}"

    with step("4 - Ro'yxatda yangi ТТН'lar boshqa zakazlarda takrorlanmaydi"):
        now = _numeric_ttns(o)
        for n in (n1, n1 + 1):
            assert now.count(n) == 1, f"ТТН {n} ro'yxatda {now.count(n)} marta (takror): {now}"
