"""
D — negativ validatsiya (CODE-041, CODE-044): ma'lumotnomalar importi (har biri 2–3 ta) + Order / Import (5 ta).
Kutilgan (test case): yozuv yaratilmaydi, javobda `errors[]` = {code, tushunarli message} yoki 400 {error_code, message} —
HTTP 500 va xom ORA-/PL-SQL/DB cheklovi matni EMAS. Xom xato qaytaradigan holatlar — known_bugs.json (strict xfail).
Har holat avval haqiqiy so'rov bilan tekshirilgan: test-results/api_topilmalar/CODE-041_tekshiruv.json.
Yozuv kodi doim `QA-API-…`: negativ kutilmaganda qabul qilinsa ham begona nom bilan yozuv paydo bo'lmaydi.
"""
import pytest

from tests.xtrade.api_tests import refs, spec
from tests.xtrade.api_tests.known_bug import known_bug

BUG_RAW = known_bug("API-BUG-002")       # xom DB cheklovi matni
BUG_500 = known_bug("API-BUG-003")       # HTTP 500, xom matn
BUG_PRICE = known_bug("API-BUG-005")
BUG_MEASURE_LEN = known_bug("API-BUG-009")   # 11+ belgili measure_code → HTTP 500
BUG_SERVICE = known_bug("API-BUG-010")       # Service import — no-op (successes, lekin yozuv yo'q)
LONG_MEASURE = "QA-API-U1XX"                 # 11 belgi, mavjud emas
NO_CODE = "QA-API-YOQ"                   # mavjud bo'lmagan bog'liq kod
QA_PRODUCT = "QA-API-YOQ-TMS"

# (test id, endpoint, massiv kaliti, yozuv, errors[0].code kutilgan qiymat)
_inv = lambda sfx, **over: {"code": refs.code(sfx), "name": f"{refs.RUN} TMC", "state": "A",                    # noqa: E731
                            "inventory_kinds": [{"inventory_kind": "G"}], "sector_codes": [{"sector_code": "002"}], **over}
_srv = lambda sfx, **over: {"code": refs.code(sfx), "name": f"{refs.RUN} xizmat", "state": "A", **over}         # noqa: E731

REJECTED = [
    pytest.param("Return Reason / Import", "return_reason", refs.without(refs.return_reason("N-RR1"), "name"), id="return_reason-name_yoq"),
    pytest.param("Return Reason / Import", "return_reason", refs.return_reason("N-RR2", state="X"), id="return_reason-state_X", marks=BUG_RAW),
    pytest.param("Return Reason / Import", "return_reason", refs.return_reason("N-RR3", name=refs.LONG_TEXT), id="return_reason-name_600", marks=BUG_500),
    pytest.param("Product group / Import", "product_group", refs.without(refs.product_group("N-PG1"), "name"), id="product_group-name_yoq", marks=BUG_RAW),
    pytest.param("Product group / Import", "product_group", refs.product_group("N-PG2", state="X"), id="product_group-state_X", marks=BUG_RAW),
    pytest.param("Product group / Import", "product_group", refs.product_group("N-PG3", product_kind="Z"), id="product_group-product_kind_Z", marks=BUG_RAW),
    pytest.param("Price type / Import", "price_type", refs.without(refs.price_type("N-PT1"), "name"), id="price_type-name_yoq", marks=BUG_RAW),
    pytest.param("Price type / Import", "price_type", refs.price_type("N-PT2", price_type_kind="Z"), id="price_type-kind_Z", marks=BUG_RAW),
    pytest.param("Price type / Import", "price_type", refs.price_type("N-PT3", currency_code=NO_CODE), id="price_type-currency_yoq_kod", marks=BUG_RAW),
    pytest.param("Natural persons / Import", "natural_person", refs.without(refs.natural_person("N-NP1"), "first_name"), id="natural_person-first_name_yoq", marks=BUG_RAW),
    pytest.param("Natural persons / Import", "natural_person", refs.natural_person("N-NP2", gender="Z"), id="natural_person-gender_Z", marks=BUG_RAW),
    pytest.param("Natural persons / Import", "natural_person", refs.natural_person("N-NP3", birthday="2000-12-31"), id="natural_person-birthday_format", marks=BUG_500),
    pytest.param("Legal entity / Import", "legal_person", refs.without(refs.legal_person("N-LP1"), "name"), id="legal_person-name_yoq", marks=BUG_RAW),
    pytest.param("Legal entity / Import", "legal_person", refs.legal_person("N-LP2", state="X"), id="legal_person-state_X", marks=BUG_RAW),
    pytest.param("Legal entity / Import", "legal_person", refs.legal_person("N-LP3", region_code=NO_CODE), id="legal_person-region_yoq_kod"),
    pytest.param("Inventory / Import", "inventory", _inv("N-INV1"), id="inventory-measure_code_yoq"),
    pytest.param("Inventory / Import", "inventory", _inv("N-INV2", measure_code=NO_CODE), id="inventory-measure_yoq_kod"),
    pytest.param("Service / Import", "service", _srv("N-SV1"), id="service-measure_code_yoq"),
    pytest.param("Service / Import", "service", _srv("N-SV2", measure_code=NO_CODE), id="service-measure_yoq_kod"),
    # CODE-044: o'z birliklari (QA-API-U1/U2) bilan — validatsiya birlikdan keyingi qadamlarga yetadi
    pytest.param("Inventory / Import", "inventory", refs.without(refs.inventory("N-INV3"), "name"), id="inventory-name_yoq", marks=BUG_RAW),
    pytest.param("Inventory / Import", "inventory", refs.inventory("N-INV4", inventory_kinds=[{"inventory_kind": "Z"}]), id="inventory-kind_Z"),
    pytest.param("Inventory / Import", "inventory", refs.inventory("N-INV5", state="X"), id="inventory-state_X", marks=BUG_RAW),
    pytest.param("Inventory / Import", "inventory", refs.inventory("N-INV6", measure_code=LONG_MEASURE), id="inventory-measure_11_belgi", marks=BUG_MEASURE_LEN),
    pytest.param("Service / Import", "service", refs.without(refs.service("N-SV3"), "short_name"), id="service-short_name_yoq", marks=BUG_RAW),
    pytest.param("Service / Import", "service", refs.service("N-SV4", state="X"), id="service-state_X", marks=BUG_SERVICE),
    pytest.param("Service / Import", "service", refs.service("N-SV5", measure_code=LONG_MEASURE), id="service-measure_11_belgi", marks=BUG_MEASURE_LEN),
]


def test_api_202_producer_unknown_person_400(api):
    """Producers / Import — daraja D. Mavjud bo'lmagan person_code → 400 {error_code, message}."""
    resp = api.post(spec.endpoint("Producers / Import").path,
                    {"producer": [{"person_code": NO_CODE, "state": "A", "code": refs.code("N-PR1")}]})
    refs.assert_error_400(resp)


def test_api_203_producer_person_without_region(api):
    """Producers / Import — daraja D. Regioni yo'q yuridik shaxs → errors[] da tushunarli xabar (region majburiy)."""
    person = refs.legal_person("N-LPR", tin="317110005")
    refs.assert_import_ok(api.post(spec.endpoint("Legal entity / Import").path, {"legal_person": [person]}), person["code"])
    code = refs.code("N-PR2")
    resp = api.post(spec.endpoint("Producers / Import").path, {"producer": [{"person_code": person["code"], "state": "A", "code": code}]})
    assert "регион" in refs.assert_import_rejected(resp, code).lower()


@pytest.mark.parametrize("person_code", [
    pytest.param(None, id="person_code_yoq"),
    pytest.param(NO_CODE, id="person_yoq_kod"),
])
def test_api_204_contract_person_400(api, api_cfg, person_code):
    """Contract / Import — daraja D. person_code yo'q / mavjud emas → 400 {error_code, message}."""
    rec = refs.contract(person_code, api_cfg["filial_code"], "N-CT1")
    if person_code is None:
        rec = refs.without(rec, "person_code")
    refs.assert_error_400(api.post(spec.endpoint("Contract / Import").path, {"contract": [rec]}))


@pytest.fixture(scope="module")
def price_type_code(api) -> str:
    rec = refs.price_type("N-PTP")
    refs.assert_import_ok(api.post(spec.endpoint("Price type / Import").path, {"price_type": [rec]}), rec["code"])
    return rec["code"]


def _order(suffix: str, **over) -> dict:
    """Asosi: mavjud ish zonasi/shtat (Order export'dan), mijoz — YO'Q kod; status D (qoralama)."""
    return {"filial_code": "001", "external_id": refs.code(suffix), "delivery_date": refs.TODAY, "room_code": "1000001",
            "robot_code": "100", "sales_manager_code": "1999", "deal_time": f"{refs.TODAY} 10:00:00", "status": "D",
            "person_code": NO_CODE, "currency_code": "860", "note": "QA-API negativ",
            "order_products": [{"inventory_kind": "G", "warehouse_code": NO_CODE, "product_code": NO_CODE,
                                "order_quant": "1", "price_type_code": NO_CODE}], **over}


@pytest.mark.parametrize("order, expected", [
    pytest.param(refs.without(_order("N-O1"), "person_code"), "клиент не найден", id="person_code_yoq"),
    pytest.param(_order("N-O2"), "клиент не найден", id="person_yoq_kod"),
    pytest.param(_order("N-O3", room_code=NO_CODE), "рабочая зона не найдена", id="room_yoq_kod"),
    pytest.param(_order("N-O4", robot_code=NO_CODE), "штат не найден", id="robot_yoq_kod"),
    pytest.param(refs.without(_order("N-O5"), "robot_code", "sales_manager_code"), "штат не найден", id="robot_code_yoq"),
])
def test_api_207_order_import_rejected(api, order, expected):
    """Order / Import — daraja D. Majburiy maydon yo'q / mavjud bo'lmagan bog'liq kod → errors[] da tushunarli xabar,
    buyurtma yaratilmaydi. (status/sana/uzun matn validatsiyasiga yetib bo'lmadi — API-S-08.)"""
    resp = api.post(spec.endpoint("Order / Import").path, {"order": [order]})
    message = refs.assert_import_rejected(resp, order["external_id"])
    assert expected in message.lower(), f"«{expected}» kutilgan, keldi: {message}"
