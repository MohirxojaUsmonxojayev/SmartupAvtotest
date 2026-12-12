"""
TC-CB-9711 — «Тип оплаты» bo'sh holda saqlangan zakazda «Номер ТТН» avtomatik to'ldiriladi (to'lov turi majburiy emas).

Jira: DEV-9711 (Customer Care, yaratilgan 17.08.2026, CLOSED) — mijozda to'lov turi tanlanmaguncha ТТН va hisob-faktura
shakllanmagan, ТТН raqami chiqmagan.
TC: SmartUp_QA/Regression/Test_caselar/03_Продажа/11_Заказы/test_cases.md (COWORK-032, 17.11 **Fail** → BUG-220).
BUG-220 (hali bor: to'lov turisiz saqlangan zakazda «Номер ТТН» bo'sh; to'lov turi tanlab saqlangach raqam beriladi) —
test yiqilgan holda qoladi: xfail(strict=True). Bug tuzatilsa XPASS → strict FAILED (xfail olib tashlanadi).
Yozuv: zakaz QA mijoz (QA-E2E Mijoz3010), TMS-1 × 1 (Rozrichnaya 110), «Тип оплаты» va ТТН bo'sh («Новый»);
4-qadam (nazorat) — «Наличные деньги» bilan qayta saqlanadi. Zakaz ТТН'siz — ro'yxatdan «ИД заказа» bo'yicha ajratiladi.
UI qadamlaridagi Playwright expect xatosi RuntimeError ga aylantiriladi — soxta XFAIL bo'lmasin.
"""
import allure
import pytest
from playwright.sync_api import Page
from qase.pytest import qase

from tests.xtrade.client_bugs import data as D
from tests.xtrade.client_bugs._action_flow import start_order
from tests.xtrade.client_bugs.pages.cb_order import CbOrder
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Заказы")]

TTN_LABEL = "Номер ТТН"


@pytest.mark.cb_bug
@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="BUG-220 / DEV-9711: «Тип оплаты» bo'sh zakazda «Номер ТТН» avtomatik berilmaydi")
@qase.id(122)  # TC-CB-9711
@title("TC-CB-9711 (DEV-9711): «Тип оплаты»siz saqlangan zakazda «Номер ТТН» avtomatik to'ldiriladi")
def test_cb_9711_ttn_without_payment_type(auth, page: Page, server: dict):
    o = CbOrder(page, server["base_url"])
    auth.switch_filial(server["default_filial"])
    try:
        with step("1 - Zakaz: Room - Yashnobod, QA mijoz, TMS-1 × 1 → «Далее» → «Завершение»: «Тип оплаты» va ТТН bo'sh"):
            before = o.top_deal_id()
            start_order(o, 1)
            o.to_finish()
            pay, ttn0 = o.finish_value("Тип оплаты"), o.finish_value("Номер товарно-транспортной накладной")
            allure.attach(f"Тип оплаты={pay!r}, ТТН={ttn0!r}", name="Завершение (saqlashdan oldin)")
            if pay or ttn0:
                raise RuntimeError(f"Old shart: «Завершение» da maydonlar bo'sh emas (Тип оплаты={pay!r}, ТТН={ttn0!r})")

        with step("2 - «Тип оплаты» va ТТН bo'sh → «Сохранить» → «Да» → zakaz «Новый»"):
            o.save(None, None)
            row = o.new_order(before, D.CLIENT_A_FULL)
            deal = row["deal_id"]
            allure.attach(str(row), name="zakaz (ro'yxat)")
            if row.get("status_name") != "Новый":
                raise RuntimeError(f"zakaz {deal} statusi «Новый» emas: {row}")

        with step(f"3 - Заказ / Просмотр → «{TTN_LABEL}» o'qiladi"):
            o.open_view(deal)
            ttn_view = o.view_field(TTN_LABEL)
            allure.attach(f"{ttn_view!r} (ro'yxat delivery_number={row.get('delivery_number')!r})", name=TTN_LABEL)

        with step("4 - (Nazorat) «Редактировать» → «Тип оплаты» = «Наличные деньги» → «Сохранить» → «Номер ТТН»"):
            o.open_edit(deal, D.CLIENT_A)
            o.to_finish()
            o.save(D.PAYMENT_CASH, None)
            o.open_view(deal)
            ttn_after = o.view_field(TTN_LABEL)
            allure.attach(repr(ttn_after), name=f"{TTN_LABEL} (Наличные деньги bilan)")
            print(f"[cb] 9711: zakaz {deal} — ТТН to'lov turisiz {ttn_view!r}, «Наличные деньги» bilan {ttn_after!r}")
    except AssertionError as e:
        raise RuntimeError(f"UI/tayyorlash xatosi (BUG-220 assert'i emas): {e}") from e

    with step(f"Natija: to'lov turisiz zakazda «{TTN_LABEL}» avtomatik raqam bilan; to'lov turi tanlangach ham mavjud"):
        assert ttn_view, f"zakaz {deal}: «Тип оплаты»siz saqlangan zakazda «{TTN_LABEL}» bo'sh (BUG-220)"
        assert ttn_after == ttn_view, \
            f"zakaz {deal}: «Наличные деньги» bilan saqlangach «{TTN_LABEL}» o'zgardi: {ttn_view!r} → {ttn_after!r}"
