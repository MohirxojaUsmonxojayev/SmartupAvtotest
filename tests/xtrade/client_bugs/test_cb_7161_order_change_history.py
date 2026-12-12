"""
TC-CB-7161 — Zakaz «История изменений» da tovar o'zgarishlari (miqdor, yangi TMC) bo'sh emas.

Jira: DEV-7161 (Customer Care, yaratilgan 30.01.2026, CLOSED) — mijozda (operator roli) zakaz tarixi ochiladi, lekin
tovar o'zgarishlari maydonlari bo'sh.
TC: SmartUp_QA/Regression/Test_caselar/03_Продажа/11_Заказы/test_cases.md (COWORK-016, 16.11 Pass).
Ma'lumot TC'dagidan farqli (mantiq bir xil): TC — Sotish sum, «Цена» qo'lda 1 000, yangi TMC TMS-2; avtotest — QA zona
narx turi Rozrichnaya: TMS-1 (110) 2 → 3 va yangi TMS litr (100) × 1 → Сумма 220 → 430. Rol — test user (mohir@xan / S3).
Jonli (s0, 24.11.2026): «История изменений» — Заказ / Просмотр tablari «Ещё» menyusida; ichki tablar Основное / ТМЦ.
Yozuv: zakaz `<cb_prefix>7161-<HHMMSS>` («Новый»).
"""
import allure
from playwright.sync_api import Page
from qase.pytest import qase

from tests.xtrade.client_bugs import data as D
from tests.xtrade.client_bugs._action_flow import start_order, ttn as make_ttn
from tests.xtrade.client_bugs.pages.cb_order import CbOrder, num
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Заказы")]


@qase.id(101)  # TC-CB-7161
@title("TC-CB-7161 (DEV-7161): «История изменений» — ТМЦ o'zgarishlari to'ldirilgan")
def test_cb_7161_order_change_history(auth, page: Page, server: dict, cb_prefix: str):
    o = CbOrder(page, server["base_url"])
    ttn = make_ttn(cb_prefix, "7161")
    auth.switch_filial(server["default_filial"])
    before = o.top_deal_id()

    with step(f"1 - Zakaz: TMS-1 × 2, Наличные деньги, ТТН {ttn} → Сумма 220, «Новый»"):
        start_order(o, 2)
        o.to_finish()
        o.save(D.PAYMENT_CASH, ttn)
        row = o.new_order(before, D.CLIENT_A_FULL)
        deal = row["deal_id"]
        assert row["delivery_number"] == ttn and num(row["total_amount"]) == 220 and row["status_name"] == "Новый", row

    with step("2-3 - «Редактировать» → TMS-1 «Кол-во» 3; yangi qator TMS litr × 1 → SKU 2, Кол-во 4, ИТОГО 430"):
        o.open_edit(deal, D.CLIENT_A)
        assert num(o.row(D.TMS1)["quantity"]) == 2, o.row(D.TMS1)
        o.set_qty(D.TMS1, 3)
        o.add(D.SKLAD, D.PRICE_TYPE, D.TMS_LITR, 1)
        f = o.footer()
        assert f["SKU"] == 2 and f["ИТОГО"] == 430, f

    with step("4 - «Далее» → «Сохранить» → «Да» → ro'yxatda Сумма 430"):
        o.to_finish()
        o.save(None, None)
        assert num(o.list_row(deal, D.CLIENT_A)["total_amount"]) == 430

    with step("5 - «История изменений» → «Основное»: eng yangi qator «Обновлен», Сумма 430; oldingilarda 220"):
        main = o.history(deal)
        allure.attach("\n".join(map(str, main)), name="История — Основное")
        assert main[0]["event_name"] == "Обновлен" and num(main[0]["total_amount"]) == 430, main[0]
        assert any(num(r["total_amount"]) == 220 for r in main[1:]), f"oldingi qatorlarda Сумма 220 yo'q: {main}"

    with step("6 - «ТМЦ»: Добавлен TMS-1 2 (220), Обновлен TMS-1 3 (330), Добавлен TMS litr 1 (100); vaqt/user to'la"):
        tmc = o.history(deal, "ТМЦ")
        allure.attach("\n".join(map(str, tmc)), name="История — ТМЦ")
        got = sorted((r["event_name"], r["gen_name"].split(" / ")[0], num(r["order_quant"]), num(r["sold_amount"]))
                     for r in tmc)
        want = sorted([("Добавлен", D.TMS1, 2, 220), ("Обновлен", D.TMS1, 3, 330), ("Добавлен", D.TMS_LITR, 1, 100)])
        assert got == want, f"ТМЦ tarixi kutilganidan farq qiladi:\n got={got}\nwant={want}"
        empty = [r for r in tmc if not r["t_timestamp"] or not r["user_name"] or not r["code"]]
        assert not empty, f"tarix qatorlarida bo'sh maydon (vaqt/foydalanuvchi/kod): {empty}"
