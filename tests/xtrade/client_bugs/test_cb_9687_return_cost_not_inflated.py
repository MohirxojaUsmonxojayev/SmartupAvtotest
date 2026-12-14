"""
TC-CB-9687 — Zakaz ИД bo'yicha vozvrat: приход summasi asl tannarxda, tannarx oshmaydi.

Jira: DEV-9687 (Customer Care, yaratilgan 14.08.2026, CLOSED) — mijozda zakaz ИД bo'yicha vozvratda приход summasi
noto'g'ri o'zgargan, tannarx sotuv narxidan yuqori chiqqan.
TC: SmartUp_QA/Regression/Test_caselar/03_Продажа/14_Возвраты/test_cases.md (COWORK-016, 16.11 Pass).
Ma'lumot TC'dagidan farqli (mantiq bir xil): TC — «Цена» qo'lda 1 000 × 5; avtotest — Sotish sum (10 000) × 5 = 50 000.
Tannarx T zakaz «Проводки» dan olinadi. 9-qadam («Остатки ТМЦ» → «Детали» partiya) avtotestda yo'q — kirim проводкаsi
(Дт 2910, Кол-во 5) bilan tekshiriladi.
Yozuvlar: zakaz ТТН `<cb_prefix>9687-<HHMMSS>` (Архив), vozvrat «Архив».
"""
import allure
from playwright.sync_api import Page
from qase.pytest import qase

from tests.xtrade.client_bugs import data as D
from tests.xtrade.client_bugs._action_flow import ttn as make_ttn
from tests.xtrade.client_bugs._return_flow import archived_order, by_cost, stock_in, stock_out
from tests.xtrade.client_bugs.pages.cb_order import CbOrder, num
from tests.xtrade.client_bugs.pages.cb_return import CbReturn
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Возвраты")]

QTY = 5
TOTAL = QTY * D.TMS1_PRICE_SUM


@qase.id(126)  # TC-CB-9687
@title("TC-CB-9687 (DEV-9687): vozvrat приходи asl tannarxda (Дт 2910 = sotuvdagi Кт 2910)")
def test_cb_9687_return_cost_not_inflated(auth, page: Page, server: dict, cb_prefix: str):
    o, rt = CbOrder(page, server["base_url"]), CbReturn(page, server["base_url"])
    ttn = make_ttn(cb_prefix, "9687")
    auth.switch_filial(server["default_filial"])

    with step(f"1-2 - Zakaz TMS-1 × {QTY} → Сумма {TOTAL}, ТТН {ttn} → Доставлен → Архив"):
        arch = archived_order(o, ttn, qty=QTY)
        deal = arch["deal_id"]
        assert num(arch["total_amount"]) == TOTAL, arch

    with step(f"3 - Архив заказов → «Проводки»: Дт 9120 / Кт 2910, Кол-во {QTY}, Сумма = {QTY} × T"):
        out = stock_out(o.archive_transactions(deal, D.CLIENT_A))
        allure.attach(str(out), name="sotuv: ombor chiqimi")
        assert out["qty"] == QTY and out["amount"] > 0, out
        costs = by_cost(out["lots"])          # [(T, dona)] — partiya bitta bo'lsa bitta juft

    with step(f"4-5 - Возвраты → «Создать»: «ИД заказа», bugungi «Дата отгрузки», WH-Yashnobod → ТМЦ: "
              f"Кол-во {QTY}/{QTY}, Цена возврата = T, Скидка = 10 000 − T, Сумма к оплате {TOTAL}"):
        rt.open_create()
        rt.main_info(deal, D.SKLAD)
        assert rt.value("Клиент").startswith(D.CLIENT_A), rt.value("Клиент")
        rt.next()
        rows = [r for r in rt.rows() if r.get("product_name", "").startswith(f"{D.TMS1} /")]
        allure.attach("\n".join(map(str, rows)), name="ТМЦ qatorlari")   # har partiya — alohida qator (CODE-126)
        assert rows, rt.rows()
        for r in rows:
            price = num(r["price"])
            assert num(r["order_quantity"]) == num(r["quantity"]), r
            assert num(r["choose_price"]) == D.TMS1_PRICE_SUM, r
            assert abs(num(r["margin"]) - (D.TMS1_PRICE_SUM - price)) < 0.01, r
            assert num(r["amount_with_margin"]) == num(r["quantity"]) * D.TMS1_PRICE_SUM, r
        got = by_cost([(num(r["quantity"]), num(r["quantity"]) * num(r["price"])) for r in rows])
        assert len(got) == len(costs) and all(abs(g[0] - c[0]) < 0.01 and g[1] == c[1] for g, c in zip(got, costs)), \
            f"«Цена возврата» (tannarx, dona) {got} ≠ sotuvdagi {costs}"
        assert sum(num(r["quantity"]) for r in rows) == QTY, rows
        assert sum(num(r["amount_with_margin"]) for r in rows) == TOTAL, rows

    with step(f"6-7 - Тип оплаты Наличные, Причина «Обмен» → «Завершение»: Сумма возврата {TOTAL} → «Архив» → «Сохранить»"):
        rt.next()
        rt.extra_info(payment=D.PAYMENT_CASH, reason="Обмен", note=f"{ttn}-R")
        rt.next()
        assert rt.finish_amount("Сумма возврата") == TOTAL
        rt.save("Архив")
        row = rt.list_row()
        assert row["status_name"] == "Архив" and num(row["total_amount"]) == TOTAL, row
        assert row["warehouse_names"] == D.SKLAD, row

    with step(f"8 - Vozvrat «Проводки»: Дт 2910 / Кт 9120, Кол-во {QTY}, Сумма = 3-qadam (tannarx oshmagan); "
              f"mijozga {TOTAL}"):
        ret = rt.transactions()
        allure.attach("\n".join(map(str, ret)), name="vozvrat проводки")
        inc = stock_in(ret)
        assert inc["qty"] == QTY, inc
        assert abs(inc["amount"] - out["amount"]) < 0.05, \
            f"vozvrat kirimi {inc['amount']} ≠ sotuvdagi chiqim {out['amount']} (tannarx o'zgargan)"
        client = sum(e["amount"] for e in ret if e["credit"] == "6310")
        assert abs(client - TOTAL) < 0.05, f"mijozga (Кт 6310) {client} ≠ {TOTAL}"
