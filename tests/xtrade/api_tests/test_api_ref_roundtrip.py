"""
C — ma'lumotnomalar round-trip (CODE-041): import → export → UI ro'yxatida ko'rinadi → qayta import (yangilash) → state=P.
Yozuvlar `QA-API-<DDMM>-<HHMMSS>-…` prefiksi bilan yaratiladi va saqlanadi. UI — admin@xan, Toshkent, modulga bitta login.
Har xatti-harakat avval haqiqiy so'rov bilan tekshirilgan: test-results/api_topilmalar/CODE-041_tekshiruv.json.
Jonli kuzatuvlar (17.11.2026):
  - UI ro'yxatlari standart holatda faqat faol yozuvlarni ko'rsatadi — state=P dan keyin yozuv qidiruvda chiqmaydi;
  - Legal entity / Export standart holatda faqat state=A ni qaytaradi (P uchun filtr `state: "P"`).
"""
import pytest

from tests.xtrade.api_tests import refs, spec
from tests.xtrade.api_tests.known_bug import known_bug
from tests.xtrade.api_tests.ui_check import ACTIVE

V2 = " v2"


def _import(api, name: str, key: str, record: dict):
    return api.post(spec.endpoint(name).path, {key: [record]})


def _export(api, name: str, body: dict, key: str) -> list:
    resp = api.post(spec.endpoint(name).path, body)
    assert resp.status == 200, f"{name}: 200 kutilgan, keldi {resp.status}: {resp.text[:1500]}"
    assert isinstance(resp.data, dict) and isinstance(resp.data.get(key), list), f"{name}: «{key}» massiv kutilgan: {resp.text[:500]}"
    return resp.data[key]


def _one(records: list, code: str, what: str, key: str = "code") -> dict:
    found = refs.by_code(records, code, key)
    assert len(found) == 1, f"{what}: export'da «{code}» bo'yicha 1 ta yozuv kutilgan, keldi {len(found)}"
    return found[0]


# ----------------------------------------------------------------------------------------------------------------------
def test_api_101_return_reason_import_ui(api, ui):
    """Return Reason / Import — daraja C. import → UI; qayta import (nom) → UI yangilangan; state=P → UI'da faollar orasida yo'q.
    Export qismi yo'q: Return Reason / Export Basic Auth bilan 403 (API-S-01) — assert yozilmagan."""
    rec = refs.return_reason()
    refs.assert_import_ok(_import(api, "Return Reason / Import", "return_reason", rec), rec["code"])
    ui.expect_row("return_reason", rec["name"], rec["code"], rec["name"], ACTIVE)      # ro'yxat qidiruvi — nom bo'yicha
    # «Просмотр» yo'q — «Изменить» formasi (saqlanmaydi). UI'da ko'rinadigan barcha import maydonlari: code, name (state — toggle)
    ui.expect_form("return_reason", rec["name"], {"Код": rec["code"], "Название": rec["name"]}, button="^Изменить$")

    upd = {**rec, "name": rec["name"] + V2}
    refs.assert_import_ok(_import(api, "Return Reason / Import", "return_reason", upd), rec["code"])
    ui.expect_row("return_reason", upd["name"], rec["code"], upd["name"], ACTIVE)

    refs.assert_import_ok(_import(api, "Return Reason / Import", "return_reason", {**upd, "state": "P"}), rec["code"])
    ui.expect_absent("return_reason", rec["name"])


def test_api_102_product_group_roundtrip(api, ui):
    """Product group / Import + Export — daraja C. import → export (code) → UI → yangilash (dublikat yo'q) → state=P."""
    rec = refs.product_group()
    refs.assert_import_ok(_import(api, "Product group / Import", "product_group", rec), rec["code"])
    got = _one(_export(api, "Product group / Export", {"code": rec["code"]}, "product_group"), rec["code"], "Product group")
    refs.assert_fields(got, rec, "Product group")
    assert len(got["product_group_types"]) == 1, f"1 ta tur kutilgan: {got['product_group_types']}"
    refs.assert_fields(got["product_group_types"][0], rec["product_group_types"][0], "Product group turi")
    ui.expect_row("product_group", rec["name"], rec["name"], ACTIVE)
    ui.expect_form("product_group", rec["name"], {"Название": rec["name"], "Код": rec["code"], "Тип": "ТМЦ", "Статус": ACTIVE})

    upd = {**rec, "name": rec["name"] + V2}
    refs.assert_import_ok(_import(api, "Product group / Import", "product_group", upd), rec["code"])
    got = _one(_export(api, "Product group / Export", {"code": rec["code"]}, "product_group"), rec["code"], "Product group (yangilash)")
    refs.assert_fields(got, upd, "Product group (yangilash)")
    assert len(got["product_group_types"]) == 1, f"yangilashdan keyin tur dublikati: {got['product_group_types']}"
    ui.expect_row("product_group", upd["name"], upd["name"], ACTIVE)

    refs.assert_import_ok(_import(api, "Product group / Import", "product_group", {**upd, "state": "P"}), rec["code"])
    got = _one(_export(api, "Product group / Export", {"code": rec["code"]}, "product_group"), rec["code"], "Product group (P)")
    assert got["state"] == "P", f"state=P kutilgan: {got}"


def _price_types(api) -> list:
    return _export(api, "Price type / Export", {"column_list": refs.PRICE_TYPE_COLUMNS, "limit": "1000", "offset": "0"}, "data")


def test_api_104_price_type_roundtrip(api, ui):
    """Price type / Import + Export — daraja C. Export'da code filtri yo'q — ro'yxatdan code bo'yicha topiladi."""
    rec = refs.price_type()
    refs.assert_import_ok(_import(api, "Price type / Import", "price_type", rec), rec["code"])
    refs.assert_fields(_one(_price_types(api), rec["code"], "Price type"), rec, "Price type")
    ui.expect_row("price_type", rec["name"], rec["name"], rec["short_name"], ACTIVE)
    ui.expect_form("price_type", rec["name"], {"Название": rec["name"], "Код": rec["code"], "Тип цены": "Цена продажи",
                                               "Альтернативное название": rec["short_name"], "Валюта": "Узбекский сум",
                                               "Статус": ACTIVE})

    upd = {**rec, "name": rec["name"] + V2}
    refs.assert_import_ok(_import(api, "Price type / Import", "price_type", upd), rec["code"])
    refs.assert_fields(_one(_price_types(api), rec["code"], "Price type (yangilash)"), upd, "Price type (yangilash)")
    ui.expect_row("price_type", upd["name"], upd["name"], ACTIVE)

    refs.assert_import_ok(_import(api, "Price type / Import", "price_type", {**upd, "state": "P"}), rec["code"])
    assert _one(_price_types(api), rec["code"], "Price type (P)")["state"] == "P"


def test_api_105_natural_person_roundtrip(api, ui):
    """Natural persons / Import + Export — daraja C. import → export (code) → UI → yangilash (dublikat yo'q).
    state=P qadami yo'q: P dan keyin yozuv export'da umuman chiqmaydi, UI esa «Активный» ko'rsatadi (API-S-04) — assert yozilmagan."""
    rec = refs.natural_person()
    refs.assert_import_ok(_import(api, "Natural persons / Import", "natural_person", rec), rec["code"])
    got = _one(_export(api, "Natural persons / Export", {"code": rec["code"]}, "natural_person"), rec["code"], "Natural person")
    refs.assert_fields(got, rec, "Natural person")
    ui.expect_row("natural_person", rec["first_name"], rec["first_name"], ACTIVE)
    # Karta person_id bo'yicha: run'ning boshqa jismoniy shaxslari (masalan hujjat zanjiri mijozi) bir xil F.I.Sh. ga ega —
    # ro'yxatdagi qatorni nom bo'yicha tanlash noaniq (jonli, 18.11.2026)
    ui.expect_view("natural_person", f"/a2/anor/mr/person/natural_person_view?person_id={got['person_id']}",
                   {"Имя": rec["first_name"], "Фамилия": rec["last_name"], "Отчество": rec["middle_name"], "Код": rec["code"],
                    "Дата рождения": rec["birthday"], "Пол": "Мужской", "Статус": ACTIVE})

    upd = {**rec, "first_name": rec["first_name"] + V2}
    refs.assert_import_ok(_import(api, "Natural persons / Import", "natural_person", upd), rec["code"])
    got = _one(_export(api, "Natural persons / Export", {"code": rec["code"]}, "natural_person"), rec["code"], "Natural person (yangilash)")
    refs.assert_fields(got, upd, "Natural person (yangilash)")
    ui.expect_row("natural_person", upd["first_name"], upd["first_name"], ACTIVE)


def test_api_106_legal_entity_roundtrip(api):
    """Legal entity / Import + Export — daraja C. import → export (code) → yangilash (dublikat yo'q) → yangi yozuv state=P bilan.
    UI qismi alohida: test_api_107 (API-S-05)."""
    rec = refs.legal_person()
    refs.assert_import_ok(_import(api, "Legal entity / Import", "legal_person", rec), rec["code"])
    got = _one(_export(api, "Legal entity / Export", {"code": rec["code"]}, "legal_person"), rec["code"], "Legal entity")
    refs.assert_fields(got, rec, "Legal entity")

    upd = {**rec, "name": rec["name"] + V2}
    refs.assert_import_ok(_import(api, "Legal entity / Import", "legal_person", upd), rec["code"])
    got = _one(_export(api, "Legal entity / Export", {"code": rec["code"]}, "legal_person"), rec["code"], "Legal entity (yangilash)")
    refs.assert_fields(got, upd, "Legal entity (yangilash)")

    passive = refs.legal_person("LPP", state="P", tin="317110002")
    refs.assert_import_ok(_import(api, "Legal entity / Import", "legal_person", passive), passive["code"])
    got = _one(_export(api, "Legal entity / Export", {"code": passive["code"], "state": "P"}, "legal_person"), passive["code"], "Legal entity (P)")
    assert got["state"] == "P", f"state=P kutilgan: {got}"


def test_api_107_legal_entity_ui(api, ui):
    """Legal entity — UI tekshiruvi: import → «Юридические лица» ro'yxatida kod bo'yicha (kod, nom, «Активный»).
    CODE-044 (17.11.2026 17:00): CODE-041 da yozilgan yuridik shaxslar ham endi ro'yxatda ko'rinadi — API-S-05 takrorlanmadi."""
    rec = refs.legal_person("LPUI", tin="317110005")
    refs.assert_import_ok(_import(api, "Legal entity / Import", "legal_person", rec), rec["code"])
    ui.expect_row("legal_person", rec["code"], rec["code"], rec["name"], ACTIVE)
    ui.expect_form("legal_person", rec["code"], {"Название": rec["name"], "Альтернативное название": rec["short_name"],
                                                 "Код": rec["code"], "Статус": ACTIVE})


@pytest.fixture(scope="module")
def own_inventory(api) -> dict:
    """Shu run'ning TMS'i (birlik QA-API-U1). Inventory price va narx UI testlari uchun."""
    rec = refs.inventory("INVP")
    refs.assert_import_ok(_import(api, "Inventory / Import", "inventory", rec), rec["code"])
    return rec


def test_api_109_inventory_roundtrip(api, ui):
    """Inventory / Import + Export — daraja C. import → export (code) → UI «ТМЦ» → yangilash (dublikat yo'q) → UI."""
    rec = refs.inventory()
    refs.assert_import_ok(_import(api, "Inventory / Import", "inventory", rec), rec["code"])
    got = _one(_export(api, "Inventory / Export", {"code": rec["code"]}, "inventory"), rec["code"], "Inventory")
    refs.assert_fields(got, rec, "Inventory")
    assert got["inventory_kinds"] == rec["inventory_kinds"] and got["sector_codes"] == rec["sector_codes"], \
        f"Inventory: tur/sektor importdagidan farq qiladi: {got['inventory_kinds']} {got['sector_codes']}"
    ui.expect_row("inventory", rec["code"], rec["code"], rec["name"], ACTIVE)
    ui.expect_form("inventory", rec["code"], {"Название": rec["name"], "Альтернативное название": rec["short_name"],
                                              "Тип ТМЦ": "Товар", "Код": rec["code"], "Статус": ACTIVE,
                                              "Вес нетто:": rec["weight_netto"], "Вес брутто:": rec["weight_brutto"]})

    upd = {**rec, "name": rec["name"] + V2}
    refs.assert_import_ok(_import(api, "Inventory / Import", "inventory", upd), rec["code"])
    got = _one(_export(api, "Inventory / Export", {"code": rec["code"]}, "inventory"), rec["code"], "Inventory (yangilash)")
    refs.assert_fields(got, upd, "Inventory (yangilash)")
    ui.expect_row("inventory", rec["code"], rec["code"], upd["name"], ACTIVE)


# ----------------------------------------------------------------------------------------------------------------------
# CODE-083: Service va Persons group — to'liq zanjir o'z (UI'da tayyorlangan) yozuvimiz orqali: import YANGILAYDI
# (yangi yozuv yaratish — API-BUG-010 / API-BUG-001, test_api_113 / test_api_103) → export (code filtri) barcha maydonlar →
# state P → A → UI ro'yxat va forma. Nom har run'da RUN bilan o'zgaradi — yangilash haqiqatan bo'lgani ko'rinadi.
# Jonli (25.11.2026): ikkala export'da mavjud code filtri ishlaydi (1 yozuv); mavjud bo'lmagan code → filtr e'tiborsiz (D-API-21).
def _export_by_code(api, name: str, key: str, code_: str) -> list:
    return refs.by_code(_export(api, name, {"code": code_}, key), code_)


@pytest.fixture(scope="module")
def own_service(api, ui) -> dict:
    """O'z xizmatimiz QA-API-SV1: export'da yo'q bo'lsa — UI'da yaratiladi (bir marta)."""
    rec = refs.OWN_SERVICE
    if not _export_by_code(api, "Service / Export", "service", rec["code"]):
        ui.create_service(rec)
        assert len(_export_by_code(api, "Service / Export", "service", rec["code"])) == 1, \
            f"UI'da yaratilgan xizmat {rec['code']} export'da yo'q"
    return rec


@pytest.fixture(scope="module")
def own_person_group(api, ui) -> dict:
    """O'z yuridik shaxs xarakteristikamiz QA-API-PRG (+ subtip): export'da yo'q bo'lsa — UI'da yaratiladi (bir marta)."""
    rec = refs.OWN_PERSON_GROUP
    if not _export_by_code(api, "Persons group / Export", "person_group", rec["code"]):
        def group_id() -> str:
            found = _export_by_code(api, "Persons group / Export", "person_group", rec["code"])
            assert len(found) == 1, f"UI'da yaratilgan xarakteristika {rec['code']} export'da yo'q"
            return found[0]["person_group_id"]
        ui.create_person_group(rec, group_id)
    return rec


def _own_service_rec(own_service: dict, **over) -> dict:
    base = refs.without(own_service, "measure_name", "product_set")
    return {**base, "name": f"{base['name']} {refs.RUN}", "short_name": f"{base['short_name']} {refs.RUN}", "state": "A", **over}


def test_api_115_service_update_roundtrip(api, ui, own_service):
    """Service / Import + Export — daraja C (mavjud yozuv). import (nom, qisqa nom, tartib raqami 2) → export (code) barcha
    maydonlar → import (tartib raqami qaytadi 1) → export → UI «Услуги» ro'yxat (kod, nom, «Активный») va «Просмотр» formasi.
    state=P qadami alohida: test_api_117 (API-BUG-013)."""
    rec = _own_service_rec(own_service, order_no="2")
    refs.assert_import_ok(_import(api, "Service / Import", "service", rec), rec["code"])
    got = _one(_export(api, "Service / Export", {"code": rec["code"]}, "service"), rec["code"], "Service")
    refs.assert_fields(got, rec, "Service")
    assert got["groups"] == [], f"Service: xarakteristika yuborilmagan, export'da: {got['groups']}"

    rec = {**rec, "order_no": own_service["order_no"]}
    refs.assert_import_ok(_import(api, "Service / Import", "service", rec), rec["code"])
    got = _one(_export(api, "Service / Export", {"code": rec["code"]}, "service"), rec["code"], "Service (yangilash 2)")
    refs.assert_fields(got, rec, "Service (yangilash 2)")

    ui.expect_row("service", rec["code"], rec["code"], rec["name"], ACTIVE)
    ui.expect_form("service", rec["code"], {"Название": rec["name"], "Рабочее название": rec["short_name"], "Код": rec["code"],
                                            "ИД": got["service_id"], "Статус": ACTIVE})


def test_api_116_person_group_update_roundtrip(api, ui, own_person_group):
    """Persons group / Import + Export — daraja C (mavjud yozuv). import (guruh va subtip nomi, subtip tartib raqami
    yangilanadi) → export (code) barcha maydonlar, subtip dublikati yo'q → state=P → export P → state=A →
    UI «Характеристики юридических лиц» ro'yxat (nom, subtiplar soni, «Активный») va «Просмотр» formasi + «Подтипы» tabi."""
    g = own_person_group
    sub = {"code": g["type_code"], "name": f"{g['type_name']} {refs.RUN}", "state": "A", "order_no": "2"}
    rec = {"code": g["code"], "name": f"{g['name']} {refs.RUN}", "person_kind": "L", "state": "A", "person_group_types": [sub]}

    def export_one(what: str) -> dict:
        found = _one(_export(api, "Persons group / Export", {"code": rec["code"]}, "person_group"), rec["code"], what)
        assert len(found["person_group_types"]) == 1, f"{what}: 1 ta subtip kutilgan: {found['person_group_types']}"
        return found

    refs.assert_import_ok(_import(api, "Persons group / Import", "person_group", rec), rec["code"])
    got = export_one("Persons group")
    refs.assert_fields(got, rec, "Persons group")
    refs.assert_fields(got["person_group_types"][0], sub, "Persons group subtipi")

    refs.assert_import_ok(_import(api, "Persons group / Import", "person_group", {**rec, "state": "P"}), rec["code"])
    assert export_one("Persons group (P)")["state"] == "P"
    refs.assert_import_ok(_import(api, "Persons group / Import", "person_group", rec), rec["code"])
    got = export_one("Persons group (A)")
    refs.assert_fields(got, rec, "Persons group (A)")

    ui.expect_row("person_group_L", rec["name"], rec["name"], "1", ACTIVE)
    ui.expect_form("person_group_L", rec["name"],
                   {"Название": rec["name"], "Порядковый номер": g["order_no"], "Тип лица": "Юридические лица",
                    "Обязательное заполнение": "Нет", "ИД": got["person_group_id"], "Статус": ACTIVE, "Код": rec["code"]},
                   items=(sub["name"], sub["code"]), items_tab="Подтипы характеристик")


def test_api_114_producer_roundtrip(api, ui):
    """Producers / Import + Export — daraja C. Yuridik shaxs (region QA-API-REG) → producer import → export'da
    person_code bo'yicha → UI «Производители»: nom, region, «Активный».
    Export'da `code` = person_code (yuborilgan code emas) va code filtri ishlamaydi (API-S-11, D-API-21) — code'ga assert yo'q."""
    person = refs.legal_person("PRLP", tin="317110006", is_client="N", region_code=refs.REGION)
    refs.assert_import_ok(_import(api, "Legal entity / Import", "legal_person", person), person["code"])
    rec = {"person_code": person["code"], "state": "A", "code": refs.code("PR"), "order_no": "7"}
    refs.assert_import_ok(_import(api, "Producers / Import", "producer", rec), rec["code"])
    got = _one(_export(api, "Producers / Export", {}, "producer"), person["code"], "Producer", key="person_code")
    refs.assert_fields(got, {"state": "A", "order_no": "7"}, "Producer")
    ui.expect_row("producer", person["name"], person["name"], refs.REGION_NAME, ACTIVE)
    # «Просмотр» yo'q — «Изменить» formasi (saqlanmaydi): nom va tartib raqami
    ui.expect_form("producer", person["name"], {"Название": person["name"], "Порядковый номер": rec["order_no"]},
                   button="^Изменить$")


@pytest.fixture(scope="module")
def contract_person(api) -> str:
    """Shartnoma kontragenti — shu run'ning o'z yuridik shaxsi."""
    rec = refs.legal_person("LPC", tin="317110004")
    refs.assert_import_ok(_import(api, "Legal entity / Import", "legal_person", rec), rec["code"])
    return rec["code"]


def _contracts(api, api_cfg, code: str) -> list:
    return _export(api, "Contract / Export", {"filial_codes": {"filial_code": api_cfg["filial_code"]}, "code": code}, "contract")


def test_api_110_contract_roundtrip(api, api_cfg, ui, contract_person):
    """Contract / Import + Export — daraja C. import → export (code) → UI → yangilash (external_id bilan, dublikat yo'q) → state=P."""
    rec = refs.contract(contract_person, api_cfg["filial_code"])
    refs.assert_import_ok(_import(api, "Contract / Import", "contract", rec), rec["code"])
    got = _one(_contracts(api, api_cfg, rec["code"]), rec["code"], "Contract")
    refs.assert_fields(got, refs.without(rec, "external_id"), "Contract")     # export javobida external_id yo'q
    ui.expect_row("contract", rec["code"], rec["code"], rec["name"], ACTIVE)
    ui.expect_form("contract", rec["code"], {"Название": rec["name"], "Дата оформления": rec["contract_date"], "Код": rec["code"],
                                             "Номер договора": rec["contract_number"], "Статус": ACTIVE,
                                             "Контрагент": refs.legal_person("LPC")["name"], "Валюта": "Узбекский сум",
                                             "Сумма договора": "1 000 000", "Примечание": rec["note"]})

    upd = {**rec, "name": rec["name"] + V2}
    refs.assert_import_ok(_import(api, "Contract / Import", "contract", upd), rec["code"])
    got = _one(_contracts(api, api_cfg, rec["code"]), rec["code"], "Contract (yangilash)")
    refs.assert_fields(got, refs.without(upd, "external_id"), "Contract (yangilash)")
    ui.expect_row("contract", rec["code"], rec["code"], upd["name"], ACTIVE)

    refs.assert_import_ok(_import(api, "Contract / Import", "contract", {**upd, "state": "P"}), rec["code"])
    assert _one(_contracts(api, api_cfg, rec["code"]), rec["code"], "Contract (P)")["state"] == "P"


def test_api_112_inventory_price_roundtrip(api, ui, own_inventory):
    """Inventory price / Import + Export — daraja C. Shu run'ning TMS'i va narx turi: import → export (price_type_codes)
    → narxni yangilash → UI «Установка цен» (faqat ko'rish): narx inputida yangi narx."""
    inv_code = own_inventory["code"]
    ptype = refs.price_type("PTP")
    refs.assert_import_ok(_import(api, "Price type / Import", "price_type", ptype), ptype["code"])

    for price in ("12345", "23456"):
        body = {"inventory_code": inv_code, "price_type": [{"price_type_code": ptype["code"], "price": price}]}
        refs.assert_import_ok(_import(api, "Inventory price / Import", "inventory", body), inv_code)
        rows = _export(api, "Inventory price / Export", {"price_type_codes": [ptype["code"]]}, "inventory")
        got = _one(rows, inv_code, f"Inventory price ({price})", key="inventory_code")
        prices = refs.by_code(got["price_type"], ptype["code"], "price_type_code")
        assert [p["price"] for p in prices] == [price], f"narx {price} kutilgan (1 ta yozuv): {got['price_type']}"
    ui.expect_price(ptype["name"], inv_code, "23 456")