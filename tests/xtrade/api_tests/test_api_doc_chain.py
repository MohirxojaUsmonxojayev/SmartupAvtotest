"""
E — hujjatlar zanjiri (CODE-042): Order, Purchase → Receipts to warehouse, Payments from clients, Return + UI tekshiruvi.
User — admin@xan (API va UI), tashkilot Toshkent. Har run o'z mijozini (`QA-API-<DDMM>-<HHMMSS>-DC`) yaratadi;
hujjatlar `QA-API-…` external_id bilan, summalar kichik. Yaratilgan ID'lar — Allure va test-results/api_created.json.
Har xatti-harakat avval haqiqiy so'rov bilan tekshirilgan: test-results/api_topilmalar/CODE-042_tekshiruv.json.
Jonli kuzatuvlar (17.11.2026):
  - Order / Import: `owner_person_code` bo'sh/yo'q → «Клиент не найден. Код клиента = » (API-S-08 sababi; D-API-23);
  - Purchase / Import: status_code — o'z xarid statusi QA-API-PST (MOKHIR-017 a, CODE-044; avval API-M-02);
  - UI ro'yxatlarida qidiruv mijoz nomi / to'lov raqami bo'yicha; deal_id va external_id bo'yicha topilmaydi.
Mavjud (faqat o'qiladigan) qiymatlar — Workspaces, Order, Payments, Inventory Balance export'laridan.
"""
from datetime import datetime

import pytest

from tests.xtrade.api_tests import created, refs, spec
from tests.xtrade.api_tests.known_bug import known_bug

ROOM, ROBOT, SALES_MANAGER = "1000001", "100", "1999"          # Workspaces / Order export: Room - Yashnobod, Main Manager
WAREHOUSE, PRODUCT, PRICE_TYPE = "QA-E2E-WH-06111242", "QA-E2E-06111242", "9001"   # Inventory Balance: qoldiq bor
PRICE, PAYMENT_TYPE, CASHBOX, CURRENCY = "15000", "PYMT:1", "777", "860"            # Payments export: Наличные, kassa 777
CASHIN_AMOUNT = "1000"
DOC_NUMBER_MAX = 20         # hujjat raqami 21 belgi → xom ORA-06502 (API-BUG-008)
NOW = datetime.now().strftime("%d.%m.%Y %H:%M:%S")


def _post(api, name: str, body: dict):
    return api.post(spec.endpoint(name).path, body)


def _export(api, name: str, body: dict, key: str) -> list:
    resp = _post(api, name, body)
    assert resp.status == 200, f"{name}: 200 kutilgan, keldi {resp.status}: {resp.text[:1500]}"
    assert isinstance(resp.data, dict) and isinstance(resp.data.get(key), list), f"{name}: «{key}» massiv kutilgan: {resp.text[:500]}"
    return resp.data[key]


def _one(records: list, value: str, key: str, what: str) -> dict:
    found = refs.by_code(records, value, key)
    assert len(found) == 1, f"{what}: export'da {key}=«{value}» bo'yicha 1 ta yozuv kutilgan, keldi {len(found)}"
    return found[0]


def _imported(resp, external_id: str, what: str) -> dict:
    """Hujjat importi muvaffaqiyatli: errors bo'sh, successes[0].code = external_id. Qaytaradi: successes[0]."""
    assert resp.status == 200, f"{what}: 200 kutilgan, keldi {resp.status}: {resp.text[:1500]}"
    assert isinstance(resp.data, dict), f"{what}: JSON obyekt kutilgan: {resp.text[:500]}"
    assert resp.data.get("errors") == [], f"{what}: errors bo'sh emas: {resp.data.get('errors')}"
    ok = resp.data.get("successes") or []
    assert len(ok) == 1 and ok[0].get("code") == external_id, f"{what}: successes da «{external_id}» kutilgan: {ok}"
    return ok[0]


# ----------------------------------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def stock(api, api_cfg):
    """Oldi-shart: mavjud QA- omborda TMS qoldig'i bor (faqat o'qish). Yo'q bo'lsa — muhit, skip."""
    rows = _export(api, "Inventory Balance / Export", {"warehouse_codes": [{"warehouse_code": WAREHOUSE}],
                   "filial_code": api_cfg["filial_code"], "begin_date": refs.TODAY, "end_date": refs.TODAY}, "balance")
    qty = sum(float(r.get("quantity") or 0) for r in rows if r.get("product_code") == PRODUCT)
    if qty < 1:
        pytest.skip(f"ma'lumot yo'q: {WAREHOUSE} omborida {PRODUCT} qoldig'i {qty} — Lead'ga savol")
    return qty


@pytest.fixture(scope="module")
def client(api) -> dict:
    """Shu run'ning mijozi (jismoniy shaxs). UI'dagi nomi: «<familiya> <ism> <otasining ismi>»."""
    rec = refs.natural_person("DC")
    refs.assert_import_ok(_post(api, "Natural persons / Import", {"natural_person": [rec]}), rec["code"])
    created.record("natural_person", code=rec["code"])
    return {**rec, "ui_name": f"{rec['last_name']} {rec['first_name']} {rec['middle_name']}"}


@pytest.fixture(scope="module")
def order(api, api_cfg, client, stock) -> dict:
    """Order / Import (status B#N) — mijoz va egasi (owner_person_code) shu run mijozi, 1 ta TMS."""
    ext = refs.code("ORD")
    rec = {"filial_code": api_cfg["filial_code"], "external_id": ext, "deal_time": NOW, "delivery_date": refs.TODAY,
           "status": "B#N", "room_code": ROOM, "robot_code": ROBOT, "sales_manager_code": SALES_MANAGER,
           "person_code": client["code"], "owner_person_code": client["code"], "currency_code": CURRENCY,
           "self_shipment": "N", "note": f"{refs.RUN} CODE-042",
           "order_products": [{"external_id": ext + "-1", "inventory_kind": "G", "warehouse_code": WAREHOUSE,
                               "product_code": PRODUCT, "order_quant": "1", "price_type_code": PRICE_TYPE,
                               "product_price": PRICE, "on_balance": "Y"}]}
    ok = _imported(_post(api, "Order / Import", {"order": [rec]}), ext, "Order / Import")
    assert ok.get("deal_id"), f"Order / Import: successes da deal_id kutilgan: {ok}"
    created.record("order", external_id=ext, deal_id=ok["deal_id"])
    return {**rec, "deal_id": ok["deal_id"]}


# ----------------------------------------------------------------------------------------------------------------------
def test_api_301_order_import_export(api, api_cfg, order):
    """Order / Import → Export (external_id) — daraja E. Export'dagi buyurtma importdagiga mos, status B#N."""
    got = _one(_export(api, "Order / Export", {"filial_code": api_cfg["filial_code"], "external_id": order["external_id"]},
                       "order"), order["external_id"], "external_id", "Order")
    refs.assert_fields(got, {"deal_id": order["deal_id"], "status": "B#N", "person_code": order["person_code"],
                             "owner_person_code": order["owner_person_code"], "room_code": ROOM, "robot_code": ROBOT,
                             "sales_manager_code": SALES_MANAGER, "currency_code": CURRENCY, "total_amount": PRICE}, "Order")
    assert len(got["order_products"]) == 1, f"Order: 1 ta TMS kutilgan: {got['order_products']}"
    refs.assert_fields(got["order_products"][0], {"product_code": PRODUCT, "warehouse_code": WAREHOUSE, "order_quant": "1",
                                                  "product_price": PRICE, "price_type_code": PRICE_TYPE}, "Order TMS")


def test_api_302_order_change_status_ui(api, api_cfg, ui, order, client):
    """Order Status Change B#N → B#E (faqat o'zi yaratgan deal_id) → Export'da B#E → UI «Заказы»: mijoz, summa, «В обработке»."""
    resp = _post(api, "Order Status Change", {"order": [{"deal_id": order["deal_id"], "status": "B#E"}]})
    _imported(resp, order["deal_id"], "Order Status Change")
    got = _one(_export(api, "Order / Export", {"filial_code": api_cfg["filial_code"], "deal_id": order["deal_id"]}, "order"),
               order["deal_id"], "deal_id", "Order")
    assert got["status"] == "B#E", f"Order: status B#E kutilgan, export'da {got['status']}"
    ui.expect_row("order", refs.RUN, client["ui_name"], "15 000", "В обработке")
    ui.expect_view("order", f"/a2/trade/tdeal/order/order_view?deal_id={order['deal_id']}",
                   {"ИД заказа": order["deal_id"], "Статус": "В обработке", "Дата отгрузки": order["delivery_date"],
                    "Рабочая зона": "Room - Yashnobod", "Штат": "Main Manager", "Клиент": client["ui_name"],
                    "Валюта": "Узбекский сум", "Сумма заказа": "15 000"})


def test_api_303_order_without_owner_rejected(api, api_cfg, client):
    """Order / Import — owner_person_code yo'q (hujjatda majburiy) → rad etiladi, buyurtma yaratilmaydi.
    Xabar matni («Клиент не найден. Код клиента = ») tekshirilmaydi — maydon noto'g'ri ko'rsatiladi, D-API-23 javobsiz."""
    ext = refs.code("ORD-NOOWN")
    rec = {"filial_code": api_cfg["filial_code"], "external_id": ext, "deal_time": NOW, "delivery_date": refs.TODAY,
           "status": "B#N", "room_code": ROOM, "robot_code": ROBOT, "sales_manager_code": SALES_MANAGER,
           "person_code": client["code"], "currency_code": CURRENCY, "self_shipment": "N",
           "order_products": [{"inventory_kind": "G", "warehouse_code": WAREHOUSE, "product_code": PRODUCT,
                               "order_quant": "1", "price_type_code": PRICE_TYPE, "product_price": PRICE}]}
    resp = _post(api, "Order / Import", {"order": [rec]})
    assert resp.status == 200 and isinstance(resp.data, dict), f"200 + JSON kutilgan: {resp.status} {resp.text[:500]}"
    assert resp.data.get("successes") == [], f"owner_person_code'siz buyurtma qabul qilindi: {resp.data.get('successes')}"
    errors = resp.data.get("errors") or []
    assert len(errors) == 1 and errors[0].get("code") == ext, f"errors da «{ext}» kutilgan: {errors}"


@pytest.fixture(scope="module")
def purchase_refs(api) -> dict:
    """Xarid uchun shu run'ning TMS'i (birlik QA-API-U1) va yetkazib beruvchisi (yuridik shaxs, is_supplier=Y)."""
    inv = refs.inventory("DCI")
    refs.assert_import_ok(_post(api, "Inventory / Import", {"inventory": [inv]}), inv["code"])
    supplier = refs.legal_person("DCS", tin="317110007", is_client="N")
    refs.assert_import_ok(_post(api, "Legal entity / Import", {"legal_person": [supplier]}), supplier["code"])
    created.record("inventory", code=inv["code"])
    created.record("legal_person", code=supplier["code"])
    return {"inventory": inv, "supplier": supplier}


def _balance(api, api_cfg, product_code: str) -> float:
    rows = _export(api, "Inventory Balance / Export", {"warehouse_codes": [{"warehouse_code": WAREHOUSE}],
                   "filial_code": api_cfg["filial_code"], "begin_date": refs.TODAY, "end_date": refs.TODAY}, "balance")
    return sum(float(r.get("quantity") or 0) for r in rows if r.get("product_code") == product_code)


def test_api_304_purchase_input_balance(api, api_cfg, ui, purchase_refs):
    """Purchase / Import (omborsiz, posted=Y, status QA-API-PST) → Export (purchase_id, purchase_item_id) →
    Receipts to warehouse / Import (status C) → Export → Inventory Balance: qoldiq +QTY → UI: xarid, kirim, qoldiq.
    Jonli (17.11.2026): warehouse_code bilan posted xarid kirimni o'zi yaratadi (input C) — shu sabab xarid omborsiz."""
    inv, supplier, qty = purchase_refs["inventory"], purchase_refs["supplier"], "2"
    before = _balance(api, api_cfg, inv["code"])

    pu_ext, pu_number = refs.code("PU"), f"QA-{refs._STAMP}-PU"
    purchase = {"filial_code": api_cfg["filial_code"], "external_id": pu_ext, "purchase_number": pu_number,
                "purchase_time": NOW, "supplier_code": supplier["code"], "currency_code": CURRENCY,
                "status_code": refs.PURCHASE_STATUS, "posted": "Y", "note": "QA-API CODE-044",
                "purchase_items": [{"external_id": pu_ext + "-1", "product_code": inv["code"], "on_balance": "Y",
                                    "inventory_kind": "G", "quantity": qty, "price": "1000"}]}
    _imported(_post(api, "Purchase / Import", {"purchase": [purchase]}), pu_ext, "Purchase / Import")
    got = _one(_export(api, "Purchase / Export", {"filial_code": api_cfg["filial_code"], "external_id": pu_ext}, "purchase"),
               pu_ext, "external_id", "Purchase")
    refs.assert_fields(got, {"supplier_code": supplier["code"], "status_code": refs.PURCHASE_STATUS, "posted": "Y",
                             "currency_code": CURRENCY}, "Purchase")
    assert len(got["purchase_items"]) == 1, f"Purchase: 1 ta TMS kutilgan: {got['purchase_items']}"
    item = got["purchase_items"][0]
    refs.assert_fields(item, {"product_code": inv["code"], "quantity": qty, "price": "1000"}, "Purchase TMS")
    created.record("purchase", external_id=pu_ext, purchase_id=got["purchase_id"], purchase_item_id=item["purchase_item_id"])

    in_ext, in_number = refs.code("IN"), f"QA-{refs._STAMP}-IN"
    receipt = {"filial_code": api_cfg["filial_code"], "external_id": in_ext, "input_number": in_number, "input_time": refs.TODAY,
               "status": "C", "warehouse_code": WAREHOUSE, "note": "QA-API CODE-044",
               "input_items": [{"external_id": in_ext + "-1", "purchase_id": got["purchase_id"],
                                "purchase_item_id": item["purchase_item_id"], "quantity": qty}]}
    _imported(_post(api, "Receipts to warehouse / Import", {"input": [receipt]}), in_ext, "Receipts to warehouse / Import")
    rin = _one(_export(api, "Receipts to warehouse / Export", {"filial_code": api_cfg["filial_code"], "external_id": in_ext},
                       "input"), in_ext, "external_id", "Input")
    refs.assert_fields(rin, {"status": "C", "warehouse_code": WAREHOUSE}, "Input")
    refs.assert_fields(rin["input_items"][0], {"purchase_id": got["purchase_id"], "product_code": inv["code"],
                                               "quantity": qty}, "Input TMS")
    created.record("input", external_id=in_ext, input_id=rin["input_id"])

    after = _balance(api, api_cfg, inv["code"])
    assert after - before == float(qty), f"Inventory Balance: qoldiq {qty} ga oshishi kerak edi: oldin {before}, keyin {after}"

    ui.expect_row("purchase", pu_number, pu_number, supplier["name"], "2 000", refs.PURCHASE_STATUS_NAME)
    ui.expect_row("input", in_number, in_number, supplier["name"], "2 000", "Завершено")
    ui.expect_form("purchase", pu_number, {"Номер заказа": pu_number, "Статус": refs.PURCHASE_STATUS_NAME,
                                           "Валюта": "Узбекский сум", "Юридическое лицо": supplier["name"],
                                           "Примечание": purchase["note"]}, items=(inv["code"], qty))
    ui.expect_form("input", in_number, {"Дата": refs.TODAY, "Статус": "Завершено", "Склад": "QA-E2E Sklad 06111242",
                                        "Примечание": receipt["note"], "Валюта": "Узбекский сум"}, items=(inv["code"], qty))
    ui.expect_row("balance", inv["code"], inv["code"], inv["name"])
    grid = ui.search("balance", inv["code"])
    assert f"| {int(after)} |" in grid + " |", f"UI qoldiq {int(after)} kutilgan: {grid[:600]}"


def test_api_305_cashin_roundtrip_ui(api, api_cfg, ui, client):
    """Payments from clients / Import (kichik summa, posted=Y) → Export (external_id) → UI «Оплаты»: raqam, mijoz, summa, «Да»."""
    ext, number = refs.code("CI"), f"QA-API-{refs._STAMP}"
    assert len(number) <= DOC_NUMBER_MAX
    rec = {"filial_code": api_cfg["filial_code"], "external_id": ext, "cashin_time": NOW, "cashin_date": refs.TODAY,
           "cashin_number": number, "client_code": client["code"], "payment_type_code": PAYMENT_TYPE,
           "currency_code": CURRENCY, "cashbox_code": CASHBOX, "amount": CASHIN_AMOUNT, "posted": "Y", "note": "QA-API CODE-042"}
    _imported(_post(api, "Payments from clients / Import", {"cashin": [rec]}), ext, "Payments from clients / Import")
    got = _one(_export(api, "Payments from clients / Export", {"filial_code": api_cfg["filial_code"], "external_id": ext},
                       "cashin"), ext, "external_id", "Cashin")
    created.record("cashin", external_id=ext, cashin_id=got.get("cashin_id"))
    refs.assert_fields(got, {"cashin_number": number, "client_code": client["code"], "payment_type_code": PAYMENT_TYPE,
                             "currency_code": CURRENCY, "cashbox_code": CASHBOX, "amount": CASHIN_AMOUNT, "posted": "Y",
                             "cashin_date": refs.TODAY}, "Cashin")
    ui.expect_row("cashin", number, number, client["ui_name"], "1 000", "Да")
    ui.expect_form("cashin", number, {"Номер оплаты": number, "Проведено": "Проведен", "Валюта": "Узбекский сум",
                                      "Тип оплаты": "Наличные деньги", "Касса": "Основная касса", "Сумма": "1 000",
                                      "Клиент": client["ui_name"], "Примечание": rec["note"]})


def test_api_306_return_roundtrip_ui(api, api_cfg, ui, order, client):
    """Return / Import (buyurtma bo'yicha, status D — qoralama, qoldiq o'zgarmaydi) → Export → UI «Возвраты»: «Черновик».
    Buyurtma B#E holatida (yetkazilmagan) — qoralama qaytarish qabul qilinadi (API-S-10, assert yo'q)."""
    ext = refs.code("RET")
    rec = {"filial_code": api_cfg["filial_code"], "external_id": ext, "order_deal_id": order["deal_id"], "deal_time": NOW,
           "delivery_date": refs.TODAY, "status": "D", "room_code": ROOM, "robot_code": ROBOT,
           "sales_manager_code": SALES_MANAGER, "person_code": client["code"], "owner_person_code": client["code"],
           "currency_code": CURRENCY, "warehouse_code": WAREHOUSE, "note": "QA-API CODE-042",
           "return_products": [{"external_id": ext + "-1", "product_code": PRODUCT, "return_quant": "1",
                                "product_price": PRICE, "price_type_code": PRICE_TYPE, "inventory_kind": "G",
                                "on_balance": "Y", "warehouse_code": WAREHOUSE}]}
    _imported(_post(api, "Return / Import", {"return": [rec]}), ext, "Return / Import")
    got = _one(_export(api, "Return / Export", {"filial_code": api_cfg["filial_code"], "external_id": ext}, "return"),
               ext, "external_id", "Return")
    created.record("return", external_id=ext, deal_id=got.get("deal_id"), order_deal_id=order["deal_id"])
    refs.assert_fields(got, {"status": "D", "order_deal_id": order["deal_id"], "person_code": client["code"],
                             "currency_code": CURRENCY, "total_amount": "-" + PRICE}, "Return")
    assert len(got["return_products"]) == 1, f"Return: 1 ta TMS kutilgan: {got['return_products']}"
    refs.assert_fields(got["return_products"][0], {"product_code": PRODUCT, "return_quant": "1", "warehouse_code": WAREHOUSE},
                       "Return TMS")
    ui.expect_row("return", refs.RUN, client["ui_name"], "15 000", "Черновик")
    ui.expect_view("return", f"/a2/anor/mdeal/return/return_view?deal_id={got['deal_id']}",
                   {"ИД возврата": got["deal_id"], "Статус": "Черновик", "Рабочая зона": "Room - Yashnobod", "Штат": "Main Manager",
                    "Склад": "QA-E2E Sklad 06111242", "ИД заказа": order["deal_id"], "Клиент": client["ui_name"],
                    "Валюта": "Узбекский сум"})

