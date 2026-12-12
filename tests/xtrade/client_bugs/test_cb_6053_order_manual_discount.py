"""
TC-CB-6053 — Zakazda «Скидка/наценка» maydoniga minus bilan qo'lda yozilgan chegirma (%, summa va zakazga) saqlanadi,
0 ga qaytmaydi.

Jira: DEV-6053 (Customer Care, yaratilgan 24.10.2025, CLOSED) — mijozda «Скидка и наценка» ga minus bilan chegirma
yozilganda qiymat darhol 0 bo'lib qolgan.
TC: SmartUp_QA/Regression/Test_caselar/03_Продажа/11_Заказы/test_cases.md (COWORK-031, 17.11 Pass).
Yozuvlar: 2 ta zakaz (QA mijoz, TMS-1 × 5), ТТН `<cb_prefix>6053-<HHMMSS>` (status «Новый»).
"""
import datetime

import allure
from playwright.sync_api import Page
from qase.pytest import qase

from config.shards import active_profile
from tests.xtrade.client_bugs import data as D
from tests.xtrade.client_bugs.pages.cb_order import CbOrder, num, require_option
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Заказы")]


def _new_order_tms1_x5(o: CbOrder):
    o.open_create()
    require_option(o.b, "Рабочая зона", D.ZONA, active_profile())
    o.step1(D.ZONA, D.SHTAT, D.CLIENT_A)
    o.add(D.SKLAD, D.PRICE_TYPE, D.TMS1, 5)
    assert num(o.row(D.TMS1)["amount"]) == 550, f"TMS-1 × 5 Сумма: {o.row(D.TMS1)}"


@qase.id(117)  # TC-CB-6053
@title("TC-CB-6053 (DEV-6053): minus chegirma (% / summa / zakazga) saqlanadi")
def test_cb_6053_order_manual_discount(auth, page: Page, server: dict, cb_prefix: str):
    o = CbOrder(page, server["base_url"])
    ttn = f"{cb_prefix}6053-{datetime.datetime.now():%H%M%S}"
    auth.switch_filial(server["default_filial"])

    with step("0 - Zakaz: QA mijoz, TMS-1 (Rozrichnaya 110) × 5 → Сумма 550"):
        _new_order_tms1_x5(o)

    with step("1 - Qator «Скидка/наценка» (%): «-10» → Сумма скидки/наценки -55, ИТОГО 495"):
        o.set_margin_percent(D.TMS1, "-10")
        r = o.row(D.TMS1)
        assert r["margin"] == "-10", f"«Скидка/наценка» 0 ga qaytdi/o'zgardi: {r}"
        assert num(r["margin_amount"]) == -55 and num(r["sold_amount"]) == 495, r
        f = o.footer()
        assert f["Сумма скидки/наценки"] == -55 and f["ИТОГО"] == 495, f

    with step("2 - «Далее» (Завершение): Сумма скидки/наценки -55, ИТОГО 495"):
        o.to_finish()
        assert num(o.finish_value("Сумма скидки/наценки")) == -55
        assert num(o.finish_value("ИТОГО")) == 495

    with step("3 - «Скидка/наценка к заказу» «-5» → к заказу -24.75, jami -79.75, ИТОГО 470.25"):
        o.set_order_margin_percent("-5")
        assert o.finish_value("Скидка/наценка к заказу") == "-5"
        assert num(o.finish_value("Сумма скидки/наценки к заказу")) == -24.75
        assert num(o.finish_value("Сумма скидки/наценки")) == -79.75
        assert num(o.finish_value("ИТОГО")) == 470.25

    with step(f"4 - «Сохранить» (ТТН {ttn}) → ro'yxatda Сумма 470.25"):
        o.save(D.PAYMENT_CASH, ttn)
        row = o.find_by_ttn(ttn)
        allure.attach(str(row), name="zakaz (%)")
        assert num(row["total_amount"]) == 470.25, f"ro'yxatda Сумма: {row}"

    with step("5 - Yangi zakaz TMS-1 × 5, summa rejimi «-50» → Сумма скидки/н… -250, ИТОГО 300"):
        _new_order_tms1_x5(o)
        o.set_margin_sum(D.TMS1, "-50")
        r = o.row(D.TMS1)
        assert r["margin"] == "-50", f"summa rejimidagi «-50» 0 ga qaytdi/o'zgardi: {r}"
        assert num(r["margin_amount"]) == -250 and o.footer()["ИТОГО"] == 300, (r, o.footer())
        o.to_finish()
        assert num(o.finish_value("Сумма скидки/наценки")) == -250

    with step("6 - «Сохранить» → Заказ / Просмотр: Итоговая сумма скидки/наценки -250, Итого 300"):
        ttn_s = f"{cb_prefix}6053-{datetime.datetime.now():%H%M%S}"   # 1-zakazdan keyin (vaqt farq qiladi)
        assert ttn_s != ttn
        o.save(D.PAYMENT_CASH, ttn_s)
        row = o.find_by_ttn(ttn_s)
        o.open_view(row["deal_id"])
        v = o.view_footer()
        allure.attach(str(v), name="zakaz (summa) — ko'rish")
        assert v["Итоговая сумма скидки/наценки"] == -250 and v["Итого"] == 300, v
