"""
F — ombor hujjatlari (CODE-046): Internal movement, Stocktaking, Write-off, Return to suppliers, Cross-organizational movement
(+ change_status) — import → export (barcha yuborilgan maydonlar) → qoldiq → UI FORMA (karta, faqat ko'rish) + negativlar.
User — admin@xan, Toshkent (001). Qoldiqqa ta'sir qiladigan hujjatlar faqat shu run'ning TMS'i bilan va faqat o'z omborlarida
(QA-API-WH1/WH2 — UI'da yaratilgan): modul boshida Purchase (ombor bilan, posted) → WH1 ga 10 dona.
Har xatti-harakat avval haqiqiy so'rov bilan tekshirilgan: test-results/api_topilmalar/CODE-046_tekshiruv.json.
Jonli kuzatuvlar (17.11.2026):
  - Return to suppliers: owner_person_code amalda majburiy (hujjatda ixtiyoriy) — bo'lmasa «Юридическое лицо не найдено. Код = » (API-S-13);
  - Cross-org: margin_kind, margin_value, vat_percent amalda majburiy (D-API-26); qabul qiluvchi — Buxoro (002);
  - Write-off status A = «В сборке» (qoldiq darhol kamayadi); sana maydonlari export'da «DD.MM.YYYY 00:00:00».
"""
from datetime import datetime

import pytest

from tests.xtrade.api_tests import created, refs, spec
from tests.xtrade.api_tests.known_bug import known_bug

WH1, WH1_NAME, WH2, WH2_NAME = refs.WAREHOUSE_1, refs.WAREHOUSE_1_NAME, refs.WAREHOUSE_2, refs.WAREHOUSE_2_NAME
CURRENCY, CURRENCY_NAME = "860", "Узбекский сум"
PRICE = "100"
TO_FILIAL, TO_FILIAL_NAME = "002", "Buxoro"
ROOM, ROBOT, ROBOT_PERSON, PRICE_TYPE, PAYMENT_TYPE = "1000001", "100", "1999", "9001", "PYMT:1"
NOW = datetime.now().strftime("%d.%m.%Y %H:%M:%S")
NO_CODE = "QA-API-YOQ"


def _post(api, name: str, body: dict):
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


def _imported(resp, code: str, what: str) -> None:
    assert resp.status == 200, f"{what}: 200 kutilgan, keldi {resp.status}: {resp.text[:1500]}"
    assert isinstance(resp.data, dict), f"{what}: JSON obyekt kutilgan: {resp.text[:500]}"
    assert resp.data.get("errors") == [], f"{what}: errors bo'sh emas: {resp.data.get('errors')}"
    assert resp.data.get("successes") == [{"code": code}], f"{what}: successes da «{code}» kutilgan: {resp.data.get('successes')}"


def _balance(api, api_cfg, warehouse: str, product: str) -> float:
    rows = _export(api, "Inventory Balance / Export", {"warehouse_codes": [{"warehouse_code": warehouse}],
                   "filial_code": api_cfg["filial_code"], "begin_date": refs.TODAY, "end_date": refs.TODAY}, "balance")
    return sum(float(r.get("quantity") or 0) for r in rows if r.get("product_code") == product)


def _header(sent: dict) -> dict:
    """Export bilan solishtiriladigan sarlavha: yuborilgan barcha skalyar maydonlar (ichki massivlar alohida)."""
    return {k: v for k, v in sent.items() if not isinstance(v, list)}


def _num(suffix: str) -> str:
    """Hujjat raqami ≤20 belgi (21+ → ORA-06502, API-BUG-008)."""
    return f"QA-{refs._STAMP}-{suffix}"


# ----------------------------------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def stock(api, api_cfg) -> dict:
    """Shu run'ning TMS'i va yetkazib beruvchisi; Purchase (ombor WH1, posted=Y) → kirim avtomatik → WH1 da 10 dona."""
    inv = refs.inventory("WHI")
    refs.assert_import_ok(_post(api, "Inventory / Import", {"inventory": [inv]}), inv["code"])
    supplier = refs.legal_person("WHS", tin="317110008", is_client="N")
    refs.assert_import_ok(_post(api, "Legal entity / Import", {"legal_person": [supplier]}), supplier["code"])
    ext = refs.code("WHPU")
    purchase = {"filial_code": api_cfg["filial_code"], "external_id": ext, "purchase_number": _num("WP"), "purchase_time": NOW,
                "supplier_code": supplier["code"], "warehouse_code": WH1, "currency_code": CURRENCY,
                "status_code": refs.PURCHASE_STATUS, "posted": "Y",
                "purchase_items": [{"product_code": inv["code"], "on_balance": "Y", "inventory_kind": "G", "quantity": "10", "price": PRICE}]}
    _imported(_post(api, "Purchase / Import", {"purchase": [purchase]}), ext, "Purchase / Import (tayyorlov)")
    created.record("inventory", code=inv["code"])
    created.record("purchase", external_id=ext, warehouse=WH1, quantity="10")
    assert _balance(api, api_cfg, WH1, inv["code"]) == 10, "tayyorlov: WH1 da 10 dona kutilgan"
    return {"inventory": inv, "supplier": supplier}


# ----------------------------------------------------------------------------------------------------------------------
def test_api_401_internal_movement(api, api_cfg, ui, stock):
    """Internal movement / Import (C) WH1 → WH2, 2 dona → Export (barcha maydonlar) → Balance (WH1 −2, WH2 +2) → UI forma."""
    inv = stock["inventory"]
    wh1, wh2 = _balance(api, api_cfg, WH1, inv["code"]), _balance(api, api_cfg, WH2, inv["code"])
    ext = refs.code("MV")
    item = {"external_id": ext + "-1", "product_code": inv["code"], "inventory_kind": "G", "on_balance": "Y", "quantity": "2"}
    rec = {"filial_code": api_cfg["filial_code"], "external_id": ext, "movement_number": _num("MV"),
           "from_movement_date": refs.TODAY, "to_movement_date": refs.TODAY, "status": "C",
           "from_warehouse_code": WH1, "to_warehouse_code": WH2, "note": "QA-API CODE-046", "movement_items": [item]}
    _imported(_post(api, "Internal movement / Import", {"movement": [rec]}), ext, "Internal movement / Import")
    got = _one(_export(api, "Internal movement / Export", {"filial_code": api_cfg["filial_code"], "external_id": ext}, "movement"),
               ext, "external_id", "Internal movement")
    created.record("internal_movement", external_id=ext, movement_id=got.get("movement_id"))
    dates = {k: rec[k] + " 00:00:00" for k in ("from_movement_date", "to_movement_date")}
    refs.assert_fields(got, {**_header(rec), **dates}, "Internal movement")
    assert len(got["movement_items"]) == 1, f"1 ta TMS kutilgan: {got['movement_items']}"
    refs.assert_fields(got["movement_items"][0], item, "Internal movement TMS")

    assert _balance(api, api_cfg, WH1, inv["code"]) == wh1 - 2, "Balance: WH1 2 ga kamayishi kerak"
    assert _balance(api, api_cfg, WH2, inv["code"]) == wh2 + 2, "Balance: WH2 2 ga oshishi kerak"
    ui.expect_form("movement", rec["movement_number"],
                   {"Статус": "Завершено", "Дата отправки": dates["from_movement_date"], "Дата принятия": dates["to_movement_date"],
                    "Со склада": WH1_NAME, "На склад": WH2_NAME, "Примечание": rec["note"]},
                   items=(inv["code"], inv["name"], "2"))


def test_api_402_stocktaking(api, api_cfg, ui, stock):
    """Stocktaking / Import (D — qoralama, qoldiq o'zgarmaydi): haqiqiy = hisob − 1 → Export (balance_quantity = hisob) → UI forma."""
    inv = stock["inventory"]
    book = _balance(api, api_cfg, WH1, inv["code"])
    ext = refs.code("ST")
    item = {"external_id": ext + "-1", "product_code": inv["code"], "inventory_kind": "G", "quantity": f"{int(book) - 1}"}
    rec = {"filial_code": api_cfg["filial_code"], "external_id": ext, "stocktaking_number": _num("ST"),
           "stocktaking_date": refs.TODAY, "status": "D", "warehouse_code": WH1, "currency_code": CURRENCY,
           "note": "QA-API CODE-046", "stocktaking_items": [item]}
    _imported(_post(api, "Stocktaking / Import", {"stocktaking": [rec]}), ext, "Stocktaking / Import")
    got = _one(_export(api, "Stocktaking / Export", {"filial_code": api_cfg["filial_code"], "external_id": ext}, "stocktaking"),
               ext, "external_id", "Stocktaking")
    created.record("stocktaking", external_id=ext, stocktaking_id=got.get("stocktaking_id"))
    refs.assert_fields(got, _header(rec), "Stocktaking")
    assert len(got["stocktaking_items"]) == 1, f"1 ta TMS kutilgan: {got['stocktaking_items']}"
    refs.assert_fields(got["stocktaking_items"][0], {**item, "balance_quantity": f"{int(book)}"}, "Stocktaking TMS")
    assert _balance(api, api_cfg, WH1, inv["code"]) == book, "Qoralama inventarizatsiya qoldiqni o'zgartirmasligi kerak"
    ui.expect_form("stocktaking", rec["stocktaking_number"],
                   {"Номер": rec["stocktaking_number"], "Статус": "Черновик", "Дата": rec["stocktaking_date"],
                    "Склад": WH1_NAME, "Валюта": CURRENCY_NAME, "Примечание": rec["note"]},
                   items=(inv["code"], f"{int(book) - 1}"))


def test_api_403_writeoff(api, api_cfg, ui, stock):
    """Write-off / Import (A — «В сборке») 1 dona → Export → Balance (−1) → UI forma."""
    inv = stock["inventory"]
    before = _balance(api, api_cfg, WH1, inv["code"])
    ext = refs.code("WO")
    item = {"external_id": ext + "-1", "product_code": inv["code"], "inventory_kind": "G", "quantity": "1"}
    rec = {"filial_code": api_cfg["filial_code"], "external_id": ext, "writeoff_number": _num("WO"), "writeoff_date": refs.TODAY,
           "status": "A", "warehouse_code": WH1, "currency_code": CURRENCY, "note": "QA-API CODE-046", "writeoff_items": [item]}
    _imported(_post(api, "Write-off / Import", {"writeoff": [rec]}), ext, "Write-off / Import")
    got = _one(_export(api, "Write-off / Export", {"filial_code": api_cfg["filial_code"], "external_id": ext}, "writeoff"),
               ext, "external_id", "Write-off")
    created.record("writeoff", external_id=ext, writeoff_id=got.get("writeoff_id"))
    refs.assert_fields(got, _header(rec), "Write-off")
    assert len(got["writeoff_items"]) == 1, f"1 ta TMS kutilgan: {got['writeoff_items']}"
    refs.assert_fields(got["writeoff_items"][0], item, "Write-off TMS")
    assert _balance(api, api_cfg, WH1, inv["code"]) == before - 1, "Balance: WH1 1 ga kamayishi kerak"
    ui.expect_form("writeoff", rec["writeoff_number"],
                   {"Статус": "В сборке", "Валюта": CURRENCY_NAME, "Склад": WH1_NAME, "Примечание": rec["note"],
                    "Сумма списания": PRICE},
                   items=(inv["code"], inv["name"]))


def test_api_404_return_to_supplier(api, api_cfg, ui, stock):
    """Return to suppliers / Import (C) o'z yetkazib beruvchisiga 1 dona → Export → Balance (−1) → UI forma.
    owner_person_code = supplier_code: busiz «Юридическое лицо не найдено. Код = » (API-S-13)."""
    inv, supplier = stock["inventory"], stock["supplier"]
    before = _balance(api, api_cfg, WH1, inv["code"])
    ext = refs.code("RS")
    item = {"external_id": ext + "-1", "product_code": inv["code"], "inventory_kind": "G", "on_balance": "Y",
            "quantity": "1", "price": PRICE}
    rec = {"filial_code": api_cfg["filial_code"], "external_id": ext, "return_number": _num("RS"), "return_time": refs.TODAY,
           "status": "C", "warehouse_code": WH1, "currency_code": CURRENCY, "supplier_code": supplier["code"],
           "owner_person_code": supplier["code"], "note": "QA-API CODE-046", "return_items": [item]}
    _imported(_post(api, "Return to suppliers / Import", {"return": [rec]}), ext, "Return to suppliers / Import")
    got = _one(_export(api, "Return to suppliers / Export", {"filial_code": api_cfg["filial_code"], "external_id": ext}, "return"),
               ext, "external_id", "Return to suppliers")
    created.record("supplier_return", external_id=ext, return_id=got.get("return_id"))
    refs.assert_fields(got, _header(rec), "Return to suppliers")
    assert len(got["return_items"]) == 1, f"1 ta TMS kutilgan: {got['return_items']}"
    refs.assert_fields(got["return_items"][0], item, "Return to suppliers TMS")
    assert _balance(api, api_cfg, WH1, inv["code"]) == before - 1, "Balance: WH1 1 ga kamayishi kerak"
    ui.expect_form("supplier_return", rec["return_number"],
                   {"Номер": rec["return_number"], "Дата": rec["return_time"], "Статус": "Завершен",
                    "Поставщик": supplier["name"], "Склад": WH1_NAME, "Валюта": CURRENCY_NAME, "Примечание": rec["note"]},
                   items=(inv["code"], "1", PRICE))


def test_api_405_cross_org_movement(api, api_cfg, ui, stock):
    """Cross-organizational Movement / Import (D, Toshkent → Buxoro, qabul ombori yo'q) → Export → Status Change D → N →
    Export'da N → UI forma: Toshkent («отправка») va Buxoro («прием» kartasi). Qoldiq o'zgarmaydi (D/N)."""
    inv = stock["inventory"]
    ext = refs.code("CM")
    item = {"external_id": ext + "-1", "from_inventory_kind": "G", "on_balance": "Y", "product_code": inv["code"],
            "quantity": "1", "price": PRICE, "margin_kind": "P", "margin_value": "0", "vat_percent": "0"}
    rec = {"from_filial_code": api_cfg["filial_code"], "external_id": ext, "from_room_code": ROOM, "from_robot_code": ROBOT,
           "from_robot_person_code": ROBOT_PERSON, "from_warehouse_code": WH1, "from_time": NOW, "to_filial_code": TO_FILIAL,
           "currency_code": CURRENCY, "price_type_code": PRICE_TYPE, "payment_type_code": PAYMENT_TYPE, "status": "D",
           "note": "QA-API CODE-046", "delivery_number": _num("CM"), "movement_items": [item]}
    _imported(_post(api, "Cross-organizational Movement / Import", {"movement": [rec]}), ext, "Cross-organizational Movement / Import")
    got = _one(_export(api, "Cross-organizational Movement / Export", {"filial_code": api_cfg["filial_code"], "external_id": ext},
                       "movement"), ext, "external_id", "Cross-org movement")
    movement_id = got["movement_id"]
    created.record("cross_org_movement", external_id=ext, movement_id=movement_id, to_filial=TO_FILIAL)
    refs.assert_fields(got, {**_header(rec), "amount": PRICE}, "Cross-org movement")
    assert len(got["movement_items"]) == 1, f"1 ta TMS kutilgan: {got['movement_items']}"
    refs.assert_fields(got["movement_items"][0], {**item, "amount": PRICE}, "Cross-org movement TMS")

    _imported(_post(api, "Cross-organizational Movement Status Change", {"movement": [{"movement_id": movement_id, "status": "N"}]}),
              movement_id, "Cross-organizational Movement Status Change")
    got = _one(_export(api, "Cross-organizational Movement / Export", {"filial_code": api_cfg["filial_code"],
                                                                       "movement_id": movement_id}, "movement"),
               movement_id, "movement_id", "Cross-org movement (N)")
    assert got["status"] == "N", f"status N kutilgan, export'da {got['status']}"
    ui.expect_form("cross_movement", movement_id,
                   {"ИД": movement_id, "Статус": "Новое", "Организация получателя": TO_FILIAL_NAME,
                    "Номер товарно-транспортной накладной": rec["delivery_number"], "Со склада": WH1_NAME,
                    "Примечание": rec["note"]},
                   items=(inv["code"], inv["name"], PRICE), row_text=WH1_NAME)
    # Qabul qiluvchi (Buxoro): «Межорг. перемещения: прием» ro'yxatida API yaratgan harakat ko'rinmaydi (API-S-14, assert yo'q),
    # karta esa URL bilan ochiladi — forma maydonlari solishtiriladi.
    ui.expect_view("cross_movement_to", f"/a2/anor/mfm/to_movement_view?movement_id={movement_id}",
                   {"Организация-отправитель": "Toshkent", "Валюта": CURRENCY_NAME,
                    "Номер товарно-транспортной накладной": rec["delivery_number"], "Склад-отправитель": WH1_NAME},
                   filial_name=TO_FILIAL_NAME)


# ----------------------------------------------------------------------------------------------------------------------
BUG_RAW = known_bug("API-BUG-002")
BUG_STATUS = known_bug("API-BUG-011")
BUG_MOVE_500 = known_bug("API-BUG-012")


def _neg(kind: str, suffix: str, **over) -> tuple[str, str, dict, str]:
    """(endpoint, massiv kaliti, yozuv, kutilgan code) — WH1 dagi o'z TMS'i bilan; TMS kodi testda qo'yiladi."""
    ext = refs.code("N-" + suffix)
    base = {
        "movement": ("Internal movement / Import", {"filial_code": "001", "external_id": ext, "from_movement_date": refs.TODAY,
                     "to_movement_date": refs.TODAY, "status": "C", "from_warehouse_code": WH1, "to_warehouse_code": WH2,
                     "movement_items": [{"inventory_kind": "G", "on_balance": "Y", "quantity": "1"}]}),
        "stocktaking": ("Stocktaking / Import", {"filial_code": "001", "external_id": ext, "stocktaking_number": _num("N" + suffix),
                        "stocktaking_date": refs.TODAY, "status": "D", "warehouse_code": WH1, "currency_code": CURRENCY,
                        "stocktaking_items": [{"inventory_kind": "G", "quantity": "1"}]}),
        "writeoff": ("Write-off / Import", {"filial_code": "001", "external_id": ext, "writeoff_number": _num("N" + suffix),
                     "writeoff_date": refs.TODAY, "status": "A", "warehouse_code": WH1, "currency_code": CURRENCY,
                     "writeoff_items": [{"inventory_kind": "G", "quantity": "1"}]}),
        "return": ("Return to suppliers / Import", {"filial_code": "001", "external_id": ext, "return_time": refs.TODAY,
                   "status": "C", "warehouse_code": WH1, "currency_code": CURRENCY,
                   "return_items": [{"inventory_kind": "G", "on_balance": "Y", "quantity": "1", "price": PRICE}]}),
    }[kind]
    rec = base[1]
    items_key = next(k for k, v in rec.items() if isinstance(v, list))
    item_over = over.pop("item", {})
    rec.update(over)
    rec[items_key][0].update(item_over)
    return base[0], items_key.split("_")[0] if kind != "stocktaking" else "stocktaking", rec, ext


NEGATIVE = [
    pytest.param("movement", "MV1", {"from_warehouse_code": NO_CODE}, id="movement-from_wh_yoq_kod"),
    pytest.param("movement", "MV2", {"item": {"quantity": "1000"}}, id="movement-qty_qoldiqdan_kop", marks=BUG_MOVE_500),
    pytest.param("movement", "MV3", {"status": "Z"}, id="movement-status_Z", marks=BUG_RAW),
    pytest.param("movement", "MV4", {"from_movement_date": ""}, id="movement-sana_yoq", marks=BUG_RAW),
    pytest.param("stocktaking", "ST1", {"warehouse_code": NO_CODE}, id="stocktaking-wh_yoq_kod"),
    pytest.param("stocktaking", "ST2", {"item": {"product_code": NO_CODE}}, id="stocktaking-tms_yoq_kod"),
    pytest.param("stocktaking", "ST3", {"status": "Z"}, id="stocktaking-status_Z", marks=BUG_STATUS),
    pytest.param("writeoff", "WO1", {"warehouse_code": NO_CODE}, id="writeoff-wh_yoq_kod"),
    pytest.param("writeoff", "WO2", {"item": {"quantity": "1000"}}, id="writeoff-qty_qoldiqdan_kop"),
    pytest.param("writeoff", "WO3", {"status": "Z"}, id="writeoff-status_Z", marks=BUG_STATUS),
    pytest.param("return", "RS1", {"supplier_code": NO_CODE, "owner_person_code": NO_CODE}, id="return-supplier_yoq_kod"),
    pytest.param("return", "RS2", {"supplier": True, "item": {"quantity": "1000"}}, id="return-qty_qoldiqdan_kop"),
    pytest.param("return", "RS3", {"supplier": True, "status": "Z"}, id="return-status_Z"),
]

