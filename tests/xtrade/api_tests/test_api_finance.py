"""
G — moliya / logistika / buyurtma qo'shimchalari (CODE-047): Cash Operations, Bank Statements, Logistics, Order Attach Data,
Visit / Export (+ Attach cash register, Order Attach Marking Codes — asosli skip) — import → export → UI forma + negativlar.
User — admin@xan, Toshkent (001). O'z yozuvlari: kassa QA-API-KASSA va operatsiya turi QA-API-CFR (hisob 6310, Приход/Расход) —
UI'da yaratilgan (MOKHIR-017 a naqshi). Bank: tashkilotning mavjud hisobi 00000001 — yangi hisob ochilmaydi (tashkilot
yuridik shaxsi sozlamasi), shuning uchun faqat posted=N (o'tkazilmagan) hujjatlar — qoldiqqa ta'sir yo'q.
Logistika: mavjud ekspeditor 1999 va mashina «2» (BMWxan) — faqat o'qiladi; reysga faqat o'z buyurtmalarimiz qo'shiladi.
Summalar: kassa ≤ 1 500 / run. Har xatti-harakat avval tekshirilgan: test-results/api_topilmalar/CODE-047_tekshiruv.json.
Jonli kuzatuvlar (17.11.2026):
  - Cash Operations: operation_number saqlanmaydi — avtomatik raqam (API-S-16); Bank Statements'da saqlanadi;
  - Logistics: lap e'tiborsiz (har mashina/kun uchun 1, 2, …), deals[].external_id = reys external_id'si (API-S-17, API-S-18).
"""
from datetime import datetime

import pytest

from tests.xtrade.api_tests import created, refs, spec
from tests.xtrade.api_tests.known_bug import known_bug

KASSA, KASSA_NAME = "QA-API-KASSA", "QA-API kassa"
REASON, REASON_NAME, COA, COA_NAME = "QA-API-CFR", "QA-API operatsiya turi", "6310", "6310. Авансы, полученные от покупателей и заказчиков"
BANK_ACCOUNT, BANK_ACCOUNT_NAME = "00000001", "Toshkent-Ras.schet"
CURRENCY, CURRENCY_NAME = "860", "Узбекский сум"
EXPEDITOR, EXPEDITOR_NAME, VAN, VAN_NAME = "1999", "Usmonxo'jayev Mohir", "2", "BMWxan"
ROOM, ROBOT, SALES_MANAGER, PRICE_TYPE = "1000001", "100", "1999", "9001"
NOW = datetime.now().strftime("%d.%m.%Y %H:%M:%S")
NO_CODE = "QA-API-YOQ"
VISIT_STATUS_UI = {"N": "Новый", "C": "Отменен", "A": "Завершен"}


def _post(api, name: str, body):
    return api.post(spec.endpoint(name).path, body)


def _export(api, name: str, body: dict, key: str) -> list:
    resp = _post(api, name, body)
    assert resp.status == 200, f"{name}: 200 kutilgan, keldi {resp.status}: {resp.text[:1500]}"
    assert isinstance(resp.data, dict) and isinstance(resp.data.get(key), list), f"{name}: «{key}» massiv kutilgan: {resp.text[:500]}"
    return resp.data[key]


def _one(rows: list, value: str, key: str, what: str) -> dict:
    found = refs.by_code(rows, value, key)
    assert len(found) == 1, f"{what}: export'da {key}=«{value}» bo'yicha 1 ta yozuv kutilgan, keldi {len(found)}"
    return found[0]


def _imported(resp, code: str, what: str) -> dict:
    assert resp.status == 200, f"{what}: 200 kutilgan, keldi {resp.status}: {resp.text[:1500]}"
    assert isinstance(resp.data, dict), f"{what}: JSON obyekt kutilgan: {resp.text[:500]}"
    assert resp.data.get("errors") == [], f"{what}: errors bo'sh emas: {resp.data.get('errors')}"
    ok = resp.data.get("successes") or []
    assert len(ok) == 1 and ok[0].get("code") == code, f"{what}: successes da «{code}» kutilgan: {ok}"
    return ok[0]


def _money(value: str) -> str:
    """UI summa formati: 1000 → «1 000»."""
    return f"{int(value):,}".replace(",", " ")


# ----------------------------------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def party(api) -> dict:
    """Kontragent — shu run'ning yuridik shaxsi (kassa/bank: corr_person_code yuridik shaxs bo'lishi kerak)."""
    rec = refs.legal_person("FNL", tin="317110009")
    refs.assert_import_ok(_post(api, "Legal entity / Import", {"legal_person": [rec]}), rec["code"])
    created.record("legal_person", code=rec["code"])
    return rec


@pytest.fixture(scope="module")
def orders(api, api_cfg, party) -> list[dict]:
    """Shu run'ning mijozi, TMS'i va 2 ta buyurtmasi (B#N): 1-si — Attach Data, 2-si — Logistics.
    Buyurtma uchun omborda qoldiq kerak («Товар не поступал на склад») — xarid (WH1, posted, 2 dona; yetkazuvchi — party)."""
    client = refs.natural_person("FNC")
    refs.assert_import_ok(_post(api, "Natural persons / Import", {"natural_person": [client]}), client["code"])
    inv = refs.inventory("FNI")
    refs.assert_import_ok(_post(api, "Inventory / Import", {"inventory": [inv]}), inv["code"])
    pu = refs.code("FNPU")
    purchase = {"filial_code": api_cfg["filial_code"], "external_id": pu, "purchase_number": f"QA-{refs._STAMP}-FP",
                "purchase_time": NOW, "supplier_code": party["code"], "warehouse_code": refs.WAREHOUSE_1, "currency_code": CURRENCY,
                "status_code": refs.PURCHASE_STATUS, "posted": "Y",
                "purchase_items": [{"product_code": inv["code"], "on_balance": "Y", "inventory_kind": "G", "quantity": "2", "price": "100"}]}
    _imported(_post(api, "Purchase / Import", {"purchase": [purchase]}), pu, "Purchase / Import (tayyorlov)")
    created.record("purchase", external_id=pu, warehouse=refs.WAREHOUSE_1, quantity="2")
    result = []
    for n in (1, 2):
        ext = refs.code(f"FNO{n}")
        rec = {"filial_code": api_cfg["filial_code"], "external_id": ext, "deal_time": NOW, "delivery_date": refs.TODAY,
               "status": "B#N", "room_code": ROOM, "robot_code": ROBOT, "sales_manager_code": SALES_MANAGER,
               "person_code": client["code"], "owner_person_code": client["code"], "currency_code": CURRENCY,
               "self_shipment": "N",
               "order_products": [{"inventory_kind": "G", "warehouse_code": refs.WAREHOUSE_1, "product_code": inv["code"],
                                   "order_quant": "1", "price_type_code": PRICE_TYPE, "product_price": "100", "on_balance": "Y"}]}
        ok = _imported(_post(api, "Order / Import", {"order": [rec]}), ext, "Order / Import (tayyorlov)")
        created.record("order", external_id=ext, deal_id=ok["deal_id"])
        result.append({**rec, "deal_id": ok["deal_id"],
                       "client_ui": f"{client['last_name']} {client['first_name']} {client['middle_name']}"})
    return result


# ----------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("kind, amount, title", [("I", "1000", "Поступление наличных"), ("E", "500", "Выдача наличных")])
def test_api_501_cash_operation(api, api_cfg, ui, party, kind, amount, title):
    """Cash Operations / Import (posted=Y, o'z kassasi, kirim 1000 / chiqim 500) → Export (barcha maydonlar) → UI forma.
    operation_number yuboriladi, lekin saqlanmaydi (API-S-16) — export'dagi avtomatik raqam bilan UI'da qidiriladi."""
    ext = refs.code(f"CO{kind}")
    rec = {"filial_code": api_cfg["filial_code"], "external_id": ext, "operation_date": refs.TODAY,
           "operation_number": f"QA-{refs._STAMP}-C{kind}", "posted": "Y", "cashbox_code": KASSA, "cashflow_reason_code": REASON,
           "cashflow_kind": kind, "corr_coa_code": COA, "corr_person_code": party["code"], "currency_code": CURRENCY,
           "amount": amount, "note": "QA-API CODE-047"}
    _imported(_post(api, "Cash Operations / Import", {"cash_operation": [rec]}), ext, "Cash Operations / Import")
    got = _one(_export(api, "Cash Operations / Export", {"filial_code": api_cfg["filial_code"], "external_id": ext},
                       "cash_operation"), ext, "external_id", "Cash operation")
    created.record("cash_operation", external_id=ext, operation_id=got.get("operation_id"), amount=amount, cashflow_kind=kind)
    refs.assert_fields(got, refs.without(rec, "operation_number"), "Cash operation")
    number = got["operation_number"]
    ui.expect_form("cash_operation", number,
                   {"Номер": number, "Дата": rec["operation_date"], "Проведено": "Да", "Касса": KASSA_NAME,
                    "Вид операции": REASON_NAME, "Счет": COA_NAME, "Сумма": _money(amount), "Валюта": CURRENCY_NAME,
                    "Юридическое лицо": party["name"], "Примечание": rec["note"]})


@pytest.mark.parametrize("kind", ["I", "E"])
def test_api_502_bank_statement(api, api_cfg, ui, party, kind):
    """Bank Statements / Import (posted=N — qoldiqqa ta'sirsiz, tashkilot hisobi 00000001) → Export (barcha maydonlar) → UI forma."""
    ext = refs.code(f"BO{kind}")
    rec = {"filial_code": api_cfg["filial_code"], "external_id": ext, "operation_date": refs.TODAY,
           "operation_number": f"QA-{refs._STAMP}-B{kind}", "posted": "N", "bank_trans_number": f"QA-TR-{refs._STAMP}",
           "bank_trans_date": refs.TODAY, "bank_account_code": BANK_ACCOUNT, "cashflow_reason_code": REASON,
           "cashflow_kind": kind, "corr_coa_code": COA, "corr_person_code": party["code"], "currency_code": CURRENCY,
           "amount": "1000", "purpose": "QA-API test", "note": "QA-API CODE-047"}
    _imported(_post(api, "Bank Statements / Import", {"bank_operation": [rec]}), ext, "Bank Statements / Import")
    got = _one(_export(api, "Bank Statements / Export", {"filial_code": api_cfg["filial_code"], "external_id": ext},
                       "bank_operation"), ext, "external_id", "Bank statement")
    created.record("bank_operation", external_id=ext, operation_id=got.get("operation_id"), posted="N")
    refs.assert_fields(got, rec, "Bank statement")
    ui.expect_form("bank_operation", rec["operation_number"],
                   {"Номер": rec["operation_number"], "Дата": rec["operation_date"], "Статус": "Нет",
                    "Вид операции": REASON_NAME, "Счет": COA_NAME, "Юридическое лицо": party["name"],
                    "Расчетный счет (организация)": BANK_ACCOUNT_NAME, "Вх. номер": rec["bank_trans_number"],
                    "Вх. дата": rec["bank_trans_date"], "Сумма": _money(rec["amount"]), "Валюта": CURRENCY_NAME,
                    "Назначение платежа": rec["purpose"], "Примечание": rec["note"]})


def test_api_503_order_attach_data(api, api_cfg, ui, orders):
    """Order Attach Data (o'z buyurtmasi): delivery_number, expeditor, van, self_shipment, note → Order / Export → UI karta."""
    order = orders[0]
    rec = {"deal_id": order["deal_id"], "delivery_number": f"QA-{refs._STAMP}-DN", "expeditor_code": EXPEDITOR,
           "van_code": VAN, "self_shipment": "N", "note": "QA-API attach"}
    _imported(_post(api, "Order Attach Data", {"order": [rec]}), order["deal_id"], "Order Attach Data")
    got = _one(_export(api, "Order / Export", {"filial_code": api_cfg["filial_code"], "deal_id": order["deal_id"]}, "order"),
               order["deal_id"], "deal_id", "Order")
    refs.assert_fields(got, rec, "Order (attach data)")
    ui.expect_row("order", refs.RUN, order["client_ui"])
    ui.expect_view("order", f"/a2/trade/tdeal/order/order_view?deal_id={order['deal_id']}",
                   {"ИД заказа": order["deal_id"], "Статус": "Новый", "Номер ТТН": rec["delivery_number"],
                    "Дата отгрузки": order["delivery_date"], "Клиент": order["client_ui"], "Сумма заказа": "100"})


def test_api_504_logistics(api, api_cfg, ui, orders):
    """Logistics / Import (o'z buyurtmasi, mavjud ekspeditor/mashina) → Export (external_id) → UI «Логистика» kartasi.
    lap va deals[].external_id tekshirilmaydi (API-S-17, API-S-18)."""
    order = orders[1]
    ext = refs.code("LG")
    rec = {"external_id": ext, "delivery_date": refs.TODAY, "expeditor_code": EXPEDITOR, "van_code": VAN, "lap": "1",
           "deals": [{"deal_id": order["deal_id"]}]}
    _imported(_post(api, "Logistics / Import", {"logistics": [rec]}), ext, "Logistics / Import")
    got = _one(_export(api, "Logistics / Export", {"external_id": ext}, "logistics"), ext, "external_id", "Logistics")
    created.record("logistics", external_id=ext, logistics_id=got.get("logistics_id"), deal_id=order["deal_id"])
    refs.assert_fields(got, {**refs.without(rec, "lap"), "expeditor_name": EXPEDITOR_NAME, "van_name": VAN_NAME}, "Logistics")
    assert [d["deal_id"] for d in got["deals"]] == [order["deal_id"]], f"Logistics: deals {got['deals']}"
    assert got["deals"][0]["status"] == "B#N", f"Logistics: buyurtma statusi B#N kutilgan: {got['deals']}"
    ui.expect_view_text("logistics", f"/a2/trade/tdeal/logistics_view?logistics_id={got['logistics_id']}",
                        (EXPEDITOR_NAME, VAN_NAME, rec["delivery_date"], order["client_ui"], "1 заказов", "Новый"))


def test_api_507_visit_export_ui(api, api_cfg, ui):
    """Visit / Export (export-only; vizit mobil'dan yaratiladi) — mavjud vizit ↔ UI «Визит» kartasi: ID, status, ish zonasi,
    foydalanuvchi, mijoz (5 maydon)."""
    rows = _export(api, "Visit / Export", {"filial_code": api_cfg["filial_code"]}, "visit")
    headers = [h for r in rows for h in r.get("visit_headers") or []]
    if not headers:
        pytest.skip("ma'lumot yo'q: Visit / Export bo'sh — serverda vizit yo'q (mobil'dan yaratiladi)")
    headers = [h for h in headers if h.get("visit_status") in VISIT_STATUS_UI]
    if not headers:
        pytest.skip("ma'lumot yo'q: Visit / Export'da ma'lum statusli vizit yo'q")
    v = sorted(headers, key=lambda h: int(h["visit_id"]))[-1]
    ui.expect_view("visit", f"/a2/trade/tvt/visit_view?visit_id={v['visit_id']}",
                   {"ID визита": v["visit_id"], "Статус": VISIT_STATUS_UI[v["visit_status"]], "Рабочая зона": v["room_name"],
                    "Пользователь": v["sales_manager_name"], "Клиент": v["person_name"]})


# ----------------------------------------------------------------------------------------------------------------------
BUG_RAW = known_bug("API-BUG-002")


def _cash(suffix: str, **over) -> tuple[str, str, dict]:
    ext = refs.code("N-" + suffix)
    return "Cash Operations / Import", "cash_operation", {
        "filial_code": "001", "external_id": ext, "operation_date": refs.TODAY, "posted": "N", "cashbox_code": KASSA,
        "cashflow_reason_code": REASON, "cashflow_kind": "I", "corr_coa_code": COA, "currency_code": CURRENCY, "amount": "1000",
        **over}


def _bank(suffix: str, **over) -> tuple[str, str, dict]:
    ext = refs.code("N-" + suffix)
    return "Bank Statements / Import", "bank_operation", {
        "filial_code": "001", "external_id": ext, "operation_date": refs.TODAY, "posted": "N", "bank_account_code": BANK_ACCOUNT,
        "cashflow_reason_code": REASON, "cashflow_kind": "I", "corr_coa_code": COA, "currency_code": CURRENCY, "amount": "1000",
        **over}

