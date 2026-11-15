"""TC-E2E-12 — Заказ (sotuv buyurtmasi, a2 3-qadamli wizard). docs/e2e/E2E_test_cases.md ga qarang.
Oldindan:
  - TC-01 ТМЦ, TC-02 narx («Цена с НДС и акцизом» to'ldirilган — SOTUVGA TAYYORLIK SHARTI),
  - TC-04 mijoz (Рабочая зона = Room - Yashnobod), TC-06 ombor (zona'ga bog'langan),
  - TC-08..11 xarid→kirim (omborда stok > 0).
DIQQAT: bu a2 forma (ESKI UI EMAS — «Старый интерфейс» test uchun, tegilmaydi).
"""
from qase.pytest import qase
from utils.step import step, title
import pytest

from config.servers import resolve_server

from .data import ENV, EXPECTED, names
from .pages.sale_order_page import SaleOrderPage

pytestmark = [pytest.mark.e2e]


@qase.id(13)  # TC-E2E-12
@title("TC-E2E-12: Заказ (sotuv) — 3 qadam; Подбор Кол-во 30 → ИТОГО 450 000, Статус Новый")
def test_12_sale_order(e2e_page, e2e, rdate):
    server = resolve_server("xtrade")
    tmc = e2e.get("tmc_name")
    client = e2e.get("natural_person")
    sklad = e2e.get("warehouse")
    assert tmc, "TC-01 ishlamagan — e2e['tmc_name'] yo'q"
    assert client, "TC-04 ishlamagan — e2e['natural_person'] yo'q"
    assert sklad, "TC-06 ishlamagan — e2e['warehouse'] yo'q"
    qty = EXPECTED["order_qty"]            # 30
    total = EXPECTED["order_sum"]          # 450 000
    so = SaleOrderPage(e2e_page, server["base_url"])

    with step(f"1 - Заказы → «Создать»; Step1 «Основное»: зона «{ENV['room']}», Клиент «{client}» → Далее"):
        so.open_list()
        so.open_create()
        so.step1_main(ENV["room"], "Main Manager", client)

    with step(f"2 - Step2 «ТМЦ»: Подбор (Склад «{sklad}», Тип цены «{ENV['price_type_sell']}»), "
                     f"{tmc} × {qty} → ИТОГО {total}"):
        itogo = so.step2_podbor(sklad, ENV["price_type_sell"], tmc, qty)
        assert itogo == str(total), f"ИТОГО kutilgan {total}, lekin '{itogo}'"

    ttn, sf = names(rdate)["sale_ttn"], names(rdate)["sale_sf"]
    with step(f"3 - Step3 «Завершение»: Тип оплаты «{ENV['payment_type']}», ТТН {ttn}, СФ {sf}, Статус Новый → Сохранить"):
        so.step3_finish(ENV["payment_type"], status="Новый", ttn=ttn, sf=sf)

    status = "Новый"
    with step(f"4 - Ro'yxatda buyurtma: ИД olish + o'z qatorida Статус «{status}»", expected=f"Статус «{status}» (TC-12 11-qadam)"):
        so.expect_in_list(client)
        order_id = so.capture_id(client)
        assert order_id, f"«{client}» buyurtmasining ИД заказа o'qilmadi"
        so.expect_row_status(client, order_id, status)

    # Zanjir identifikatori: matnli номер yo'q → «ИД заказа» (TC-13 status-transition uchun) + klient
    e2e["sale_order_id"] = order_id
    e2e["sale_order_client"] = client
    e2e["sale_order_status"] = status
    e2e["order_qty"] = qty
    e2e["order_sum"] = total
    print(f"[E2E-12] Sotuv buyurtmasi yaratildi — ИД {order_id}, {client}, {tmc} × {qty}, "
          f"ИТОГО {total}, Статус {status}")
