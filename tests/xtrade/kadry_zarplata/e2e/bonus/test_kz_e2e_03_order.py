"""
E2E-03 — Заказ: Рабочая зона Room - Yashnobod, Штат QA-KZ-AT-Shtat (ТП avtomatik QA-KZ-AT-Xodim), Client-1,
TMS-1 × 1 × 10 000 (WH-Yashnobod, Sotish sum), Тип оплаты Наличные деньги, Дата отгрузки bugun → Сохранить →
Статус «Архив» (T18_javob_4 kpi_zanjir 4: A02-16-047/049 shu sozlamalar bilan chetlanadi).
0-qadam: Дашборд bazaviy Факт (04-qadam farqni tekshiradi) va Результат «Обновить» bazaviy Факт (05-qadam farqi;
CODE-010: zanjir har run'da yuradi — oyning oldingi buyurtmalari Факт ga kiradi).
Assert (tasdiqlangan): Статус Архив, Сумма заказа 10 000; ТП = QA-KZ-AT-Xodim.
"""
from qase.pytest import qase

from utils.step import step, title

from ...data import AT, ORDER, names
from ...pages.bonus_page import BonusPage
from ...pages.kpi_dashboard_page import KpiDashboardPage
from ...pages.kz_base_page import num
from ...pages.order_page import KzOrderPage


@qase.id(201)  # TC-KDR-E2E-A, qadam 03
@title("E2E-03: Заказ QA-KZ-AT-Shtat, TMS-1 × 1 × 10 000 → Архив")
def test_kz_e2e_03_order(kz_page, kz_server, kz_data, chain, chain_attach):
    base = kz_server["base_url"]
    so = KzOrderPage(kz_page, base)
    total = ORDER["qty"] * ORDER["price"]
    note = names(kz_data["d"], "E2E")["hisob"].replace("Hisob", "Zakaz")

    with step("0 - Дашборд по КПЭ: bazaviy Факт (joriy oy)"):
        chain["dash_fact_before"] = KpiDashboardPage(kz_page, base).fact()

    with step(f"0b - Результат → {AT['shtat']} / {chain['month']} → «Обновить»: bazaviy Факт"):
        d0 = BonusPage(kz_page, base).result_detail(AT["shtat"], chain["month"], chain["kpi_name"], refresh=True)
        chain["result_fact_before"] = num(d0["Факт"])
        print(f"[E2E-03] Результат bazaviy Факт={chain['result_fact_before']:,.0f}")

    with step(f"1 - Заказ: {ORDER['zona']}, Штат {AT['shtat']}, {ORDER['client']}, {ORDER['product']} × {ORDER['qty']}, "
              f"{ORDER['payment_type']} → Сохранить"):
        known = set(so.order_ids(ORDER["client"]))
        itogo, tp = so.create(ORDER["zona"], AT["shtat"], ORDER["client"], ORDER["sklad"], ORDER["price_type"],
                              ORDER["product"], ORDER["qty"], ORDER["payment_type"], note)
        order_id = so.new_order_id(ORDER["client"], known)
        chain.update(order_id=order_id, order_tp=tp)
        print(f"[E2E-03] buyurtma {order_id}, ИТОГО {itogo}, ТП {tp!r}")

    with step(f"2 - Buyurtma {order_id}: Статус → «Архив» → Да"):
        so.archive(ORDER["client"], order_id)

    with step("3 - Ko'rish: Статус, Сумма заказа, ТП", expected=f"Архив, {total}, {AT['xodim']}"):
        v = so.view_values(order_id)
        print(f"[E2E-03] ko'rish: {v}")

    assert itogo == str(total), f"ИТОГО={itogo}, kutilgan {total}"
    assert AT["xodim"] in tp, f"ТП avtomatik={tp!r}, kutilgan {AT['xodim']}"
    assert v["Статус"] == "Архив", f"Статус={v['Статус']!r} (buyurtma {order_id})"
    assert num(v["Сумма заказа"]) == total, f"Сумма заказа={v['Сумма заказа']!r}, kutilgan {total}"
